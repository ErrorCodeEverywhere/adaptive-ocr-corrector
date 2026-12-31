"""Optional OCR evidence. Scores describe the observed text, not the correction."""
from difflib import SequenceMatcher
import math

from .match_fields import check_keys

TRUST = 0.90
UNCERTAIN = 0.35


def _unit(value):
    if value is None:
        return None
    if type(value) not in (float, int) or not 0 <= value <= 1 or not math.isfinite(value):
        raise ValueError("OCR confidence must be a finite number from 0 to 1 or None")
    return float(value)


def tesseract_confidence(score):
    """Normalize a Tesseract score on 0..100. -1 marks unavailable data."""
    if score is None:
        return None
    if type(score) not in (float, int) or not (score == -1 or 0 <= score <= 100):
        raise ValueError("Expected a Tesseract confidence in 0..100 or -1")
    return None if score == -1 else score / 100.0


def read_scores(raw, field):
    word = _unit(field.get("ocr_confidence"))
    chars = field.get("char_confidences")
    if chars is not None:
        if not isinstance(chars, (list, tuple)) or len(chars) != len(raw):
            raise ValueError("Supply one character confidence per original Unicode code point")
        chars = tuple(_unit(value) for value in chars)
    return None if word is None and chars is None else (word, chars)


def affected(raw, candidate):
    """Use original string positions. Insertions consult the immediate neighbors."""
    indices = set()
    for tag, start, end, _, _ in SequenceMatcher(None, raw, candidate, autojunk=False).get_opcodes():
        if tag == "insert":
            indices.update(i for i in (start - 1, start) if 0 <= i < len(raw))
        elif tag != "equal":
            indices.update(range(start, end))
    return sorted(indices)


def assess(raw, candidate, scores):
    if scores is None:
        return None
    word, chars = scores
    indices = affected(raw, candidate) if chars is not None else []
    # Missing glyph evidence must not turn an incomplete set into a confident vote.
    complete = bool(indices) and all(chars[i] is not None for i in indices)
    glyph = min(chars[i] for i in indices) if complete else None
    signals = [v for v in (word, glyph) if v is not None]
    if not signals:
        return None
    if min(signals) >= TRUST:
        action = "hold"
    elif max(signals) <= UNCERTAIN:
        action = "weak-reading"
    else:
        action = "unchanged"
    return {"word": word, "glyph_min": glyph, "indices": indices, "action": action}


def apply_guard(row, scores):
    if row["status"] != "suggestion":
        return
    evidence = assess(row["raw"], row["value"], scores)
    if evidence is None:
        return
    row["ocr_evidence"] = evidence
    if evidence["action"] == "hold":
        evidence.update(proposed=row["value"], proposed_basis=row["basis"])
        row.update(status="review", value=row["raw"], basis="ocr-veto")


def passage_scores(data, tokens):
    entries = data.get("ocr_tokens", [])
    if not isinstance(entries, (tuple, list)):
        raise ValueError("ocr_tokens must be a list of token observations")
    if not entries:
        return {}
    positions = {t.start: t.value for t in tokens}
    result = {}
    for entry in entries:
        check_keys(entry, {"start", "raw", "ocr_confidence", "char_confidences"})
        start, raw = entry.get("start"), entry.get("raw")
        if (type(start) is not int or start in result or not isinstance(raw, str)
                or not raw or positions.get(start) != raw):
            raise ValueError("Each OCR score must match a unique original token start and spelling")
        result[start] = read_scores(raw, entry)
    return result
