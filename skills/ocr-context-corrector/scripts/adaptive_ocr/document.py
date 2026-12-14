"""Read-only, per-document vocabulary from the original OCR stream only."""
from collections import defaultdict
from dataclasses import dataclass
from itertools import islice
import re
from typing import Optional

from .api import Corrector
from .chinese import HAN, review_chinese
from .combined import Combined
from .balanced import select_positions
from .engine import read_scores, assess
from .passage import tokenize
from .safeguards import LEADING, changes_meaning, lexicon, reflow
from .sentence_first import COMMON, Reading, deletions, spelling

_WORD = re.compile("[a-z]{3,35}")
_PAIRS = (("rn", "m"), ("cl", "d"), ("vv", "w"), ("in", "h"))
_VETO = {"word-boundary", "missing-space", "conflict", "protected", "deferred",
         "strong-reading", "polarity", "inflection", "disagreement", "ocr-veto",
         "valid-word", "verified-conflict"}


@dataclass(frozen=True)
class DocumentResult:
    """A preview. Raw rows are available even when two fragments are rejoined."""
    readings: tuple
    blocks: tuple
    term_count: int
    text: Optional[str] = None
    mode: str = "light"
    model_positions: int = 0


def _cost(a, b):
    """Bounded visual distance: one edit, one glyph confusion or two edits."""
    if a == b:
        return 0
    if abs(len(a)-len(b)) > 2:
        return 3
    if len(a) == len(b):
        locations = [i for i, pair in enumerate(zip(a, b)) if pair[0] != pair[1]]
        if len(locations) == 1:
            return 1
        if len(locations) == 2:
            i, j = locations
            if i + 1 == j and a[i] == b[j] and a[j] == b[i]:
                return 1
    for first, second in _PAIRS:
        for u, v in ((first, second), (second, first)):
            if len(a)-len(b) == len(u)-len(v):
                for i in range(len(a)-len(u)+1):
                    if a.startswith(u, i) and a[:i]+v+a[i+len(u):] == b:
                        return 1
    # Banded Levenshtein, clipped outside the two-edit band.
    prev = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        current = [i] + [3]*len(b)
        for j in range(max(1, i-2), min(len(b), i+2)+1):
            current[j] = min(prev[j]+1, current[j-1]+1, prev[j-1]+(x != b[j-1]))
        prev = current
    return min(prev[-1], 3)


def _segments(blocks, rows):
    pos = 0
    for block in blocks:
        segment = []
        for field in block:
            row = rows[pos]
            if row.status != "protected" and row.basis != "word-boundary":
                segment.append(pos)
            if (row.status == "protected" or row.basis == "word-boundary"
                    or field.get("end") or row.raw.endswith((".", "?", "!", ";"))):
                if segment:
                    yield segment
                segment = []
            pos += 1
        if segment:
            yield segment


def _quality(scores):
    word, chars = scores or (None, None)
    if word is not None:
        return word
    return min(chars) if chars and None not in chars else None


def _inflected(word, english):
    """Do not collapse plausible inflections, including classical plurals."""
    if word.endswith("a") and any(word[:-1]+end in english for end in ("um", "on")):
        return True
    for ending in ("ing", "ed", "er", "est", "es", "s", "ly"):
        if word.endswith(ending) and len(word)-len(ending) >= 4:
            stem = word[:-len(ending)]
            if stem in english or stem+"e" in english:
                return True
    return False


def _keys(word):
    yield word
    yield from deletions(word)


class _Vocabulary:
    """Short-lived inverted index. Samples are deduplicated by local context."""
    def __init__(self, blocks, rows):
        self.english = lexicon()
        self.words = [row.raw.casefold() for row in rows]
        self.scores = [read_scores(f["raw"], f) for block in blocks for f in block]
        self.context = {}
        self.occurrences = defaultdict(dict)
        for seq in _segments(blocks, rows):
            for j, pos in enumerate(seq):
                word = self.words[pos]
                raw = rows[pos].raw
                if (not raw.isascii() or not _WORD.fullmatch(word)
                        or not (raw.islower() or raw.istitle() or raw.isupper())):
                    continue
                left = tuple(self.words[k] for k in seq[max(0,j-3):j])
                right = tuple(self.words[k] for k in seq[j+1:j+4])
                self.context[pos] = (left, right)
                score = _quality(self.scores[pos])
                if (word in COMMON or len(word) < 4 or (score is not None and score < .80)):
                    continue
                # Identical repeated headings should not manufacture consensus.
                self.occurrences[word].setdefault((left, right), pos)

        self.clues = {}
        self.index = defaultdict(set)
        self.long = defaultdict(set)
        self.terms = {}
        for word, samples in self.occurrences.items():
            known = word in self.english
            if len(samples) < 2 and (not known or len(word) < 5):
                continue
            self.terms[word] = samples
            self.clues[word] = {w for left,right in samples for w in left+right}
            for key in _keys(word):
                self.index[key].add(word)
            if len(word) >= 6:
                for key in (word[:3], word[-3:]):
                    self.long[key].add(word)

    def find(self, pos):
        raw = self.words[pos]
        if (pos not in self.context or raw in self.english or raw in COMMON
                or len(raw) < 4 or raw in self.terms or _inflected(raw, self.english)):
            return None
        scores = self.scores[pos]
        q = _quality(scores)
        left, right = self.context[pos]
        nearby = {w for w in left+right if w not in COMMON and _WORD.fullmatch(w)}
        # A plausible omitted space takes precedence over dropping a prefix.
        splits = []
        for prefix in LEADING:
            if not raw.startswith(prefix):
                continue
            rest = raw[len(prefix):]
            samples = self.terms.get(rest)
            if (samples and len(rest) >= 4 and rest in self.english
                    and (len(samples) >= 2 or len(rest) >= 7)):
                splits.append((prefix, rest, samples))
        if len(splits) > 1:
            return None
        if splits and raw in self.terms:
            return None
        if splits:
            prefix, rest, samples = splits[0]
            word = prefix+" "+rest
            return word, dict(proposed=word, occurrences=len(samples), parts=[prefix, rest],
                              source_indices=list(islice(samples.values(), 3)))
        candidates = set()
        for key in _keys(raw):
            candidates.update(self.index.get(key, ()))
        if len(raw) >= 6:
            for key in (raw[:3], raw[-3:]):
                bucket = self.long.get(key, ())
                if len(bucket) <= 48:
                    candidates.update(bucket)
        if len(candidates) > 96:
            return None
        choices = []
        for word in sorted(candidates):
            if abs(len(word)-len(raw)) > 2 or changes_meaning(raw, word):
                continue
            cost = _cost(raw, word)
            if cost > 2 or (raw.endswith(word) and raw[:-len(word)] in LEADING):
                continue
            # An entire suffix change can alter morphology rather than fix a glyph.
            if cost == 2 and raw[:4] == word[:4] and raw.endswith(("ing", "ous", "ive", "ity")):
                continue
            evidence = assess(raw, word, scores)
            if evidence and evidence["action"] == "hold":
                continue
            samples = self.terms[word]
            count = len(samples)
            known = word in self.english
            matches = nearby & self.clues[word]
            own = len(self.occurrences.get(raw, ()))
            if own >= 2 and (not known or count < 3*own or cost > 1):
                continue
            weak = q is not None and q <= .65
            # For an unfamiliar term, repetition alone can be a systematic error.
            if not known and (count < 2 or not matches):
                continue
            if cost == 2 and (min(len(raw), len(word)) < 7 or count < 2
                              or not (matches or weak)):
                continue
            if not matches and not weak and count == 1 and word.endswith(raw):
                continue
            if count == 1 and not (matches or weak or min(len(raw), len(word)) >= 6):
                continue
            if min(len(raw),len(word)) <= 4 and (count < 2 or not matches):
                continue
            points = 5*(2-cost) + 2*min(count, 3) + 2*min(len(matches), 2) + int(known)
            info = dict(proposed=word, occurrences=count, edit_cost=cost,
                        shared_cues=sorted(matches)[:3], dictionary=known,
                        source_indices=list(islice(samples.values(), 3)))
            if evidence:
                info["ocr"] = evidence
            choices.append((points,word,info))
        choices.sort(reverse=True)
        if not choices or (len(choices)>1 and choices[0][0]-choices[1][0]<3):
            return None
        return choices[0][1:]

    def apply(self, rows):
        result = []
        for pos, row in enumerate(rows):
            if row.status in {"keep","protected"} or row.basis in _VETO:
                result.append(row)
                continue
            if (row.status == "suggestion" and self.words[pos] in self.terms
                    and len(self.terms[self.words[pos]]) >= 2
                    and len(self.terms.get(row.text.casefold(), ())) < 3*len(self.terms[self.words[pos]])):
                result.append(Reading(row.raw,row.raw,"review","document-conflict",
                                      {"proposed":row.text, "reason":"original also attested"}))
                continue
            choice = self.find(pos)
            if not choice:
                result.append(row)
                continue
            word, info = choice
            text = spelling(row.raw, word)
            if row.status == "suggestion":
                if row.text.casefold() != word:
                    info["other"] = row.text
                    result.append(Reading(row.raw, row.raw, "review","document-conflict", info))
                else:
                    result.append(row)
            else:
                info["proposed"] = text
                result.append(Reading(row.raw,text,"suggestion","document",info))
        return result


def _from_text(text, protected_spans):
    tokens = list(tokenize(text, protected_spans))
    blocks, spans, block = [], [], []
    for i,t in enumerate(tokens):
        if not t.value or len(t.value)>256:
            if block:
                blocks.append(block)
                block = []
            continue
        end = tokens[i+1].start if i+1 < len(tokens) else len(text)
        gap = text[t.end:end]
        hard = bool(re.search(r"\n\s*\n|\t| {2,}",gap))
        block.append(dict(raw=t.value, protected=t.blocked,
                          end=hard or any(c in gap for c in ".!?;。！？"),
                          line_break=bool(re.fullmatch(r"\r?\n", gap))))
        spans.append((t.start,t.end))
        if hard:
            blocks.append(block)
            block = []
    if block:
        blocks.append(block)
    return blocks, spans


def _render(text, spans, blocks, rows):
    result = []
    last = 0
    fields = [f for block in blocks for f in block]
    for i, (row, (a,b)) in enumerate(zip(rows,spans)):
        if (i and fields[i-1].get("line_break") and row.basis == "word-boundary"
                and row.evidence.get("joined")):
            result.extend((text[last:spans[i-1][1]-1],row.raw))
            last=b
        elif row.status == "suggestion":
            result.extend((text[last:a],row.text))
            last=b
    return "".join(result)+text[last:]


def review_document(document, *, use_document=True, predictor=None, protected_spans=(),
                    mode=None, max_masks=None, language="auto", chinese_model=None):
    """Process one document with no project DB. Pass text or a list of token blocks.

    The document vocabulary expires at return. Source indices count tokens from
    zero across blocks. Do not pool independent documents in the same call.

    Omit mode for the original behavior (deep with a predictor, light otherwise).
    Han text automatically selects Chinese review. Use language='en' to force
    the legacy English route. Balanced caps positions, not ONNX passes.
    Set chinese_model for Chinese semantic review.
    """
    if type(use_document) is not bool:
        raise ValueError("use_document must be boolean")
    if language not in ("auto", "en", "zh", "mixed"):
        raise ValueError("language must be auto, en, zh or mixed")
    chinese = language in ("zh", "mixed")
    if language == "auto":
        if isinstance(document, str):
            chinese = bool(HAN.search(document))
        elif isinstance(document, (list, tuple)):
            chinese = any(isinstance(f, dict) and isinstance(f.get("raw"), str)
                          and HAN.search(f["raw"]) for block in document
                          if isinstance(block, (list, tuple)) for f in block)
    if chinese:
        if mode is None:
            mode = "deep" if chinese_model is not None else "light"
        if mode not in ("light", "balanced", "deep"):
            raise ValueError("mode must be light, balanced or deep")
        if max_masks is not None and (mode != "balanced" or type(max_masks) is not int or max_masks < 0):
            raise ValueError("max_masks requires balanced mode and a nonnegative integer")
        if mode != "light" and chinese_model is None:
            raise ValueError("Chinese semantic review needs chinese_model or --zh-model DIR")
        rows,blocks,count,text,used=review_chinese(
            document, protected_spans=list(protected_spans), use_document=use_document,
            model=chinese_model, mode=mode, max_masks=max_masks)
        return DocumentResult(rows,blocks,count,text,mode,used)
    if mode is None:
        mode = "deep" if predictor is not None else "light"
    if mode not in ("light", "balanced", "deep"):
        raise ValueError("mode must be light, balanced or deep")
    if mode != "light" and predictor is None:
        raise ValueError("Balanced and deep require a predictor or --model DIR")
    if max_masks is not None and (mode != "balanced" or type(max_masks) is not int or max_masks < 0):
        raise ValueError("max_masks requires balanced mode and a nonnegative integer")
    is_text = isinstance(document,str)
    if is_text:
        blocks, spans = _from_text(document,list(protected_spans))
    else:
        if protected_spans:
            raise ValueError("Use protected fields with structured input")
        blocks = document
    with Corrector("ephemeral") as empty:
        initial = Combined(empty, predictor if mode == "deep" else None)
        rows = initial.review(blocks)
        positions = initial.calls
        vocab = _Vocabulary(blocks, rows) if use_document else None
        size = len(vocab.terms) if vocab else 0
        if vocab:
            rows = vocab.apply(rows)
        if mode == "balanced":
            semantic = Combined(empty, predictor)
            selected = select_positions(blocks, rows, semantic, max_masks)
            if selected:
                # The model sees the original text, not earlier guesses.
                proposals = semantic.review(blocks, selected=selected)
                positions = semantic.calls
                for i in selected:
                    proposal = proposals[i]
                    if proposal.basis == "masked" and proposal.status == "suggestion":
                        rows[i] = proposal
                if vocab:
                    # Reuse the same frozen evidence to check semantic conflicts.
                    checked = vocab.apply(rows)
                    for i in selected:
                        rows[i] = checked[i]
    rendered = _render(document,spans,blocks,rows) if is_text else None
    continuous = tuple(tuple(seq) for seq in reflow(blocks,rows))
    return DocumentResult(tuple(rows), continuous, size, rendered, mode, positions)
