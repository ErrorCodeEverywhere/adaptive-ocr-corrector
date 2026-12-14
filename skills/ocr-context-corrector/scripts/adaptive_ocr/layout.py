"""Read-only layout review for one upright, left-to-right text block."""
from dataclasses import dataclass
from difflib import SequenceMatcher
from math import isfinite
from statistics import median
from typing import Optional


def _box(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 4 or
            any(type(i) is not int or i < 0 for i in value) or
            value[0] >= value[2] or value[1] >= value[3]):
        raise ValueError("Expected nonempty half-open integer bounds (left, top, right, bottom)")
    return tuple(value)


def _score(value):
    if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Use a finite line confidence in [0, 1]")


@dataclass(frozen=True)
class OCRLine:
    text: str
    box: tuple
    score: Optional[float] = None

    def __post_init__(self):
        if not isinstance(self.text, str) or not self.text.strip() or len(self.text.splitlines()) != 1:
            raise ValueError("Supply a nonempty, single-line reading")
        if "\n" in self.text or "\r" in self.text:
            raise ValueError("Split multi-line input first")
        object.__setattr__(self, "box", _box(self.box))
        if self.score is not None:
            _score(self.score)


@dataclass(frozen=True)
class RetryRequest:
    box: tuple
    reason: str
    indices: tuple
    original: str
    confidence: Optional[float]


@dataclass(frozen=True)
class RetryDecision:
    request: RetryRequest
    status: str
    candidate: Optional[str] = None
    confidence: Optional[float] = None


@dataclass(frozen=True)
class LayoutResult:
    raw: str
    ordered: str
    text: str
    order: tuple
    decisions: tuple


def _center(box):
    return (box[1]+box[3])/2


def _height(box):
    return box[3]-box[1]


def _intersects(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _union(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def ink_bands(gray, width, height, *, dark=False):
    """Estimate horizontal ink bands from tightly packed 8-bit grayscale bytes."""
    if (type(width) is not int or type(height) is not int or min(width, height) <= 0
            or type(dark) is not bool or not isinstance(gray, bytes) or len(gray) != width*height):
        raise ValueError("Expected width * height grayscale bytes and a boolean dark flag")
    mask = bytes(int(i > 78 if dark else i < 177) for i in range(256))
    bands = []
    for y in range(height):
        row = gray[width*y:width*(y+1)].translate(mask)
        if row.count(1) < 2:
            continue
        left, right = row.find(b"\1"), row.rfind(b"\1")+1
        if not bands or bands[-1][3] != y:
            bands.append((left, y, right, y+1))
        else:
            prev = bands[-1]
            bands[-1] = (min(left, prev[0]), prev[1], max(right, prev[2]), y+1)
    return tuple(b for b in bands if _height(b) >= 3 and b[2]-b[0] >= 4)


def _rows(lines):
    # Anchor to the first box in a row, avoiding transitive vertical drift.
    groups = []
    for i in sorted(range(len(lines)), key=lambda j: _center(lines[j].box)):
        b = lines[i].box
        if groups:
            a = lines[groups[-1][0]].box
            if _center(b)-_center(a) <= .40*min(_height(a), _height(b)):
                groups[-1].append(i)
                continue
        groups.append([i])
    for group in groups:
        ids = tuple(sorted(group, key=lambda j: lines[j].box[0]))
        boxes = [lines[j].box for j in ids]
        scores = [lines[j].score for j in ids]
        score = min(scores) if None not in scores else None
        yield (_union(boxes), ids, " ".join(lines[j].text for j in ids), score)


def _requests(lines, rows, bands, protected):
    typical = median([_height(b) for b in bands]) if bands else 0
    claims = {}
    for i, (box, ids, text, score) in enumerate(rows):
        if not bands:
            continue
        nearest = min(range(len(bands)), key=lambda j: abs(_center(bands[j])-_center(box)))
        band = bands[nearest]
        if abs(_center(band)-_center(box)) <= .52*max(_height(box), _height(band)):
            claims.setdefault(nearest, []).append(i)
    candidates = []
    for k, b in enumerate(bands):
        if _height(b) < max(3, typical*.55) or _height(b) > typical*1.7:
            continue
        owners = claims.get(k, ())
        if len(owners) > 1 or any(_intersects(b, x) for x in protected):
            continue
        if not owners:
            if b[2]-b[0] < 1.5*_height(b):
                continue
            if any(min(b[3], a[3])-max(b[1], a[1]) > .5*_height(b)
                   for a, _, _, _ in rows):
                continue
            candidates.append((0, b[0]-b[2], _center(b), None, RetryRequest(b, "missing", (), "", None)))
            continue
        index = owners[0]
        a, ids, raw, score = rows[index]
        if any(_intersects(a, x) for x in protected):
            continue
        gaps = [a[0]-b[0], b[2]-a[2]]
        gaps.extend(lines[y].box[0]-lines[x].box[2] for x, y in zip(ids, ids[1:]))
        gap = max(gaps)
        if gap > max(_height(b)*1.6, (b[2]-b[0])*.12):
            reason, priority, rank = "partial", 1, -gap
        elif score is not None and score < .90 and sum(c.isalnum() for c in raw) >= 3:
            reason, priority, rank = "weak", 2, score
        else:
            continue
        candidates.append((priority, rank, _center(b), index, RetryRequest(b, reason, ids, raw, score)))
    return sorted(candidates, key=lambda x: x[:3])


def _accept(req, text, score):
    if not isinstance(text, str) or len(text) > 4096 or not text.strip() or len(text.splitlines()) != 1:
        return False
    if any(ord(c) < 32 for c in text) or "\ufffd" in text:
        return False
    if req.reason == "missing":
        return score >= .90 and sum(c.isalnum() for c in text) >= 2
    before, after = (''.join(c for c in t.casefold() if c.isalnum()) for t in (req.original, text))
    if len(before) < 3 or len(before) > 4096 or before == after:
        return False
    match = SequenceMatcher(None, before, after, autojunk=False)
    if req.reason == "partial":
        common = sum(b.size for b in match.get_matching_blocks())
        return score >= .88 and len(after) >= len(before)+2 and common >= .80*len(before)
    return (score >= .92 and score >= req.confidence+.045 and match.ratio() >= .80
            and len(after) >= len(before)
            and [c for c in before if c.isdigit()] == [c for c in after if c.isdigit()])


def review_layout(lines, *, bands=(), retry=None, max_retries=3, retry_weak=False, protected_boxes=()):
    """Order one block, then request at most max_retries local line reads.

    A callback receives a RetryRequest and returns (text, confidence).
    All results are previews. No OCR model, database, or disk access is required.
    """
    if type(max_retries) is not int or max_retries < 0:
        raise ValueError("max_retries must be a nonnegative integer")
    if type(retry_weak) is not bool:
        raise ValueError("retry_weak must be boolean")
    lines = tuple(lines)
    if any(not isinstance(x, OCRLine) for x in lines):
        raise ValueError("Expected OCRLine objects")
    if retry is not None and not callable(retry):
        raise ValueError("retry must be callable")
    bands = sorted((_box(x) for x in bands), key=_center)
    if any(a[3] > b[1] for a, b in zip(bands, bands[1:])):
        raise ValueError("Ink bands must be vertically disjoint")
    protected = tuple(_box(x) for x in protected_boxes)
    rows = list(_rows(lines))
    order = tuple(r[1] for r in rows)
    raw = "\n".join(x.text for x in lines)
    ordered = "\n".join(r[2] for r in rows)
    output = [(_center(r[0]), r[2]) for r in rows]
    decisions = []
    for n, (_, _, y, index, req) in enumerate(_requests(lines, rows, bands, protected)):
        if req.reason == "weak" and not retry_weak:
            decisions.append(RetryDecision(req, "review"))
            continue
        if retry is None or n >= max_retries:
            decisions.append(RetryDecision(req, "review" if retry is None else "deferred"))
            continue
        try:
            text, score = retry(req)
            _score(score)
            if not isinstance(text, str):
                raise ValueError("Expected a text reading")
        except Exception:
            decisions.append(RetryDecision(req, "failed"))
            continue
        accepted = _accept(req, text, score)
        decisions.append(RetryDecision(req, "suggestion" if accepted else "review", text, score))
        if accepted:
            if index is None:
                output.append((y, text))
            else:
                output[index] = (y, text)
    preview = "\n".join(s for _, s in sorted(output, key=lambda row: row[0]))
    return LayoutResult(raw, ordered, preview, order, tuple(decisions))
