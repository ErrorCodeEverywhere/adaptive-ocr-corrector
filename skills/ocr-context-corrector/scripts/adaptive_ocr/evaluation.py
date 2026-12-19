"""Paired, on-device OCR measurements. Never save examples or call a reader."""
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Optional
from unicodedata import normalize


def _clean(value):
    if not isinstance(value, str):
        raise TypeError("Expected text for each OCR stage and reference")
    if len(value) > 12000:
        raise ValueError("Evaluate one passage of up to 12000 characters at a time")
    return "".join(normalize("NFC", value).split())


def _reference(value):
    if value is None:
        return None
    text = _clean(value)
    if not text:
        raise ValueError("Supply a nonblank reference or omit it")
    return text


def _distance(ref, text, *, align=False):
    """Myers bit vectors. Trace one minimum edit path with two bits per cell."""
    if ref == text:
        return 0, Counter()
    if not ref:
        return len(text), Counter({0: len(text)}) if align else Counter()
    matches = {}
    for i, ch in enumerate(ref):
        matches[ch] = matches.get(ch, 0) | (1 << i)
    width = len(ref)
    top = (1 << width) >> 1
    positive, negative, errors = -1, 0, width
    path = []
    for ch in text:
        x = matches.get(ch, 0) | negative
        equal = (((x & positive) + positive) ^ positive) | x
        down = negative | ~(equal | positive)
        up = positive & equal
        errors += bool(down & top) - bool(up & top)
        shifted = (down << 1) | 1
        positive = (up << 1) | ~(equal | shifted)
        negative = shifted & equal
        if align:
            # A positive difference marks a predecessor one edit cheaper.
            path.append((positive, down))
    slots = Counter()
    if align:
        i, j = len(text), width
        while i or j:
            if i and j and text[i-1] == ref[j-1]:
                i -= 1
                j -= 1
            elif not i or (j and path[i-1][0] & (1 << (j-1))):
                j -= 1
                slots[2*j+1] += 1  # missing reference character
            elif not j or path[i-1][1] & (1 << (j-1)):
                i -= 1
                slots[2*j] += 1    # extra character in the gap before j
            else:
                i -= 1
                j -= 1
                slots[2*j+1] += 1  # substitution
    return errors, slots


@dataclass(frozen=True)
class StageScore:
    stage: str
    characters: int
    changes: Optional[int]
    errors: Optional[int]
    accuracy_pct: Optional[float]
    fixed: Optional[int]
    introduced: Optional[int]
    delta_pp: Optional[float]


@dataclass(frozen=True)
class Evaluation:
    reference_chars: Optional[int]
    stages: tuple
    timings_ms: dict

    def to_dict(self):
        """Numeric report only. Excludes the reference and all OCR passages."""
        return {"reference_chars": self.reference_chars, "stages": [asdict(s) for s in self.stages],
                "timings_ms": dict(self.timings_ms)}


def evaluate_stages(stages, reference=None, *, timings_ms=None):
    """Score an ordered mapping of text snapshots. Consecutive scores are paired."""
    target = _reference(reference)
    if not stages:
        raise ValueError("Supply at least one stage")
    scores = []
    prior = previous = None
    for name, value in stages.items():
        text = _clean(value)
        changes = None if prior is None else _distance(prior, text)[0]
        errors = accuracy = fixed = introduced = delta = None
        if target is not None:
            if changes == 0:
                errors, slots = scores[-1].errors, previous
            else:
                errors, slots = _distance(target, text, align=True)
            accuracy = 100 - 100 * errors / len(target)
            if previous is not None:
                fixed = sum((previous - slots).values())
                introduced = sum((slots - previous).values())
                delta = 100 * (fixed - introduced) / len(target)
            previous = slots
        scores.append(StageScore(name, len(text), changes, errors, accuracy, fixed, introduced, delta))
        prior = text
    return Evaluation(len(target) if target else None, tuple(scores), dict(timings_ms or {}))
