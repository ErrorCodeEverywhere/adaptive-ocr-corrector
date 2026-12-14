"""Select unresolved OCR positions before invoking an optional local mask model."""
from math import ceil
from string import ascii_lowercase

from .engine import read_scores
from .safeguards import block_risk, boundary
from .sentence_first import COMMON, WORD


def _nearby_spelling(word, lexicon):
    """Look for a single edit in the predictor vocabulary without storing user input."""
    for i, old in enumerate(word):
        prefix, suffix = word[:i], word[i+1:]
        if prefix + suffix in lexicon:
            return True
        if any(c != old and prefix + c + suffix in lexicon for c in ascii_lowercase):
            return True
    for i in range(len(word) + 1):
        prefix, suffix = word[:i], word[i:]
        if any(prefix + c + suffix in lexicon for c in ascii_lowercase):
            return True
    return False


def _groups(blocks, rows):
    offset = 0
    for block in blocks:
        group = []
        for f in block:
            row = rows[offset]
            if row.status != "protected":
                group.append((offset, f))
            if (row.status == "protected" or f.get("end")
                    or row.raw.endswith((".", "?", "!", ";"))):
                if group:
                    yield group
                group = []
            offset += 1
        if group:
            yield group


def select_positions(blocks, rows, reviewer, max_masks):
    """Use original spellings and scores only. Never chain edits or cross boundaries."""
    available = sum(r.status != "protected" for r in rows)
    limit = min(128, ceil(available / 40)) if max_masks is None else max_masks
    if not limit:
        return frozenset()
    unfamiliar = sum(r.status == "review" and r.basis == "insufficient" for r in rows)
    wide = unfamiliar > .035 * available
    ranked = []
    known = reviewer.predictor.known
    for group in _groups(blocks, rows):
        if len(group) < 4:
            continue
        fields = [(r["raw"], r["raw"].casefold(), read_scores(r["raw"], r)) for _, r in group]
        noisy = block_risk(fields, reviewer.known, reviewer.english)
        for pos, (idx, _) in enumerate(group):
            row = rows[idx]
            raw, word, scores = fields[pos]
            if (row.status != "review" or row.basis not in {"insufficient", "familiar"}
                    or not raw.isascii() or not WORD.fullmatch(word) or word in COMMON
                    or not (raw.islower() or raw.isupper() or raw.istitle())
                    or boundary(fields, pos)):
                continue
            variant = word in reviewer.variant_sources
            if word in known and not variant:
                continue
            score, chars = scores or (None, None)
            low_char = bool(chars and any(v is not None and v <= .35 for v in chars))
            if score is not None and score >= .90 and not low_char:
                continue
            if not (variant or noisy or low_char or (score is not None and score < .85)):
                continue
            if word in reviewer.english and not variant and (score is None or score > .60):
                continue
            nearby = variant or _nearby_spelling(word, known)
            if not nearby and (not wide or len(word) < 6 or len(word) > 16 or word in reviewer.english):
                continue
            # Prefer strong readable context. A sentence of mostly broken words
            # gives the model little information, even at low OCR confidence.
            neighbors = [v for j, (_,v,_) in enumerate(fields[max(pos-3,0):pos+4],
                                                       max(pos-3,0)) if j != pos]
            clear = sum(v in reviewer.english or v in known for v in neighbors)
            support = sum(v in known and len(v) >= 4 and v not in COMMON for v in neighbors)
            if not variant and (clear < 2 or (not nearby and clear < 3)):
                continue
            weight = (10*int(variant) + clear + min(2, support) + int(low_char)
                      + int(len(word) >= 5) + int(score is not None and score < .55)
                      + 3*int(nearby)
                      - 2*int(word in reviewer.english))
            ranked.append((-weight, idx))
    return frozenset(idx for _,idx in sorted(ranked)[:limit])
