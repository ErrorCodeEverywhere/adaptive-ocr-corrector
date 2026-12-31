"""Optional, offline semantic evidence for unresolved OCR candidates."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import re

from .transfer import trigrams


REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
FILES = {
    "model_qint8_avx512_vnni.onnx": "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
# Subtract a fixed reference direction before comparing short E5 inputs.
# These anchors never depend on a project, corrections or test examples.
ANCHORS = ("the of about this how language people home general place example something "
           "other thing data news present current point make definition support common "
           "may process one group all see and without information term role a an").split()


def verify_files(folder):
    root = Path(folder).expanduser()
    for name, expected in FILES.items():
        source = root / name
        digest = sha256()
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError(f"Unexpected {name}. Check multilingual-e5-small revision {REVISION}.")
    return root


class LocalE5:
    """CPU inference from pinned local files. No download or remote inference."""

    def __init__(self, folder):
        root = verify_files(folder)
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise RuntimeError("Install the optional semantic dependencies with pip install '.[semantic]'") from exc

        self._np = np
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        options.inter_op_num_threads = 1
        self._session = ort.InferenceSession(str(root / next(iter(FILES))), sess_options=options,
                                             providers=["CPUExecutionProvider"])
        self._tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self._tokenizer.enable_truncation(max_length=96)
        self._tokenizer.no_padding()
        self._center = np.mean([self._encode(s) for s in ANCHORS], axis=0)
        self._vector = lru_cache(maxsize=4096)(self._centered)

    def _encode(self, phrase):
        np = self._np
        encoded = self._tokenizer.encode("query: " + phrase)
        ids = np.array([encoded.ids], dtype=np.int64)
        mask = np.array([encoded.attention_mask], dtype=np.int64)
        inputs = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        states = self._session.run(["last_hidden_state"], inputs)[0][0]
        avg = states[mask[0].astype(bool)].mean(axis=0)
        return avg / max(np.linalg.norm(avg), 1e-12)

    def _centered(self, phrase):
        v = self._encode(phrase) - self._center
        return v / max(self._np.linalg.norm(v), 1e-12)

    def clear_cache(self):
        """Drop in-memory input and vocabulary embeddings."""
        self._vector.cache_clear()

    def best(self, context, profile):
        """Return the strongest centered cosine and the evidence that produced it."""
        np = self._np
        a = np.stack([self._vector(x) for x in context])
        b = np.stack([self._vector(x) for x in profile])
        scores = a @ b.T
        i, j = np.unravel_index(int(scores.argmax()), scores.shape)
        return float(scores[i, j]), context[i], profile[j]


# Common function words make poor evidence for a domain-specific reading.
STOP = frozenset(("the and are for with was were from that this there their these those "
                  "has had have can could would into not than also which been when").split())


def fragments(text):
    parts = re.findall(r"[^\W\d_]+", text[:512])
    return sorted({w for w in parts if w not in STOP and 2 <= len(w) <= 64 and
                   (len(w) >= 3 or not w.isascii())})[:12]


def rerank(row, text, matcher, terms, index, transfer):
    """Use vectors only inside the spelling candidate set. Abstain on conflicts."""
    if (matcher is None or row["status"] not in ("review", "keep")
            or not row["candidates"] or not text or len(row["candidates"]) > 8):
        return
    if any(r["matched"] or r.get("shared") or r["excluded_by"] for r in row["candidates"]):
        return
    # A vector hint must not undo an explicit spelling veto.
    if any(c.get("ranking", {}).get("decision") in {"closer-spelling", "small-margin",
                                                    "unresolved-alternative"} for c in row["candidates"]):
        return
    raw = row["raw"].casefold()
    if not raw.isalpha() or len(raw) > 64:
        return
    options = []
    for candidate in row["candidates"]:
        word = candidate["word"]
        target = word.casefold()
        if raw == target:
            continue
        explicit = (word, raw) in transfer.explicit
        if not explicit:
            if (raw in transfer.known or len(raw) < 4 or len(target) < 5
                    or not (trigrams(raw) - transfer.grams)):
                continue
            if (len(raw) == 4 and transfer.by_shape.get(raw, {}).get(word, 0) < 3
                    and len(transfer.repeats.get((raw, word), ())) < 2):
                continue
        if transfer.targets.get(raw, set()) - {word}:
            continue
        hints = index.get(raw, {}).get(word, set()) | set(terms.get(word, {}).get("cues", ()))
        if hints:
            options.append((candidate, sorted(hints - STOP)[:48] + [target], explicit))
    if not options:
        return
    nearby = fragments(text)
    if not nearby:
        return
    phrase = " ".join(text[:512].split())
    if len(phrase) <= 96 and 2 <= len(phrase.split()) <= 6 and len(nearby) >= 2:
        nearby.append(phrase)
    raw_profile = {raw}
    for word, hints in index.get(raw, {}).items():
        if word.casefold() == raw:
            raw_profile.update(hints)
    reference = matcher.best(nearby, [raw] + sorted(raw_profile - {raw})[:48])[0]
    scores = []
    for candidate, profile, explicit in options:
        score, observed, cue = matcher.best(nearby, profile)
        candidate["semantic"] = {"cosine": round(score, 5), "neighbor": observed, "cue": cue}
        scores.append((score, candidate, explicit))
    scores.sort(key=lambda entry: -entry[0])
    score, winner, explicit = scores[0]
    runner = max(reference, scores[1][0]) if len(scores) > 1 else reference
    gap = score - runner
    winner["semantic"]["margin"] = round(gap, 5)
    if not (score >= (0.36 if explicit else 0.32) and gap >= (0.10 if explicit else 0.08)):
        return
    winner["basis"] = "semantic"
    row.update(status="suggestion", value=winner["word"], basis="semantic")
