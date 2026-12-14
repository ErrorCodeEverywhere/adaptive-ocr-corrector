"""Read-only previews for horizontal pages. No dictionaries or reference text required."""
from bisect import bisect_right
from dataclasses import dataclass
from statistics import median
from math import isfinite
from difflib import SequenceMatcher
import keyword
import re

from .layout import (OCRLine, RetryDecision, _box, _center, _height, _intersects,
                     _rows, _requests, _accept, _score)

_KINDS = ("auto", "text", "columns", "table", "code")
_HAN = re.compile(r"[\u3400-\u9fff]")
_PY = re.compile(r"^(?:def |class |async def |import |from \S+ import |return |yield |elif |for .+ in |with .+ as |if .+:|else:|try:|except )")


@dataclass(frozen=True)
class PageResult:
    raw: str
    ordered: str
    text: str
    kind: str
    order: tuple
    dividers: tuple
    cells: tuple
    decisions: tuple
    flags: tuple


def _gaps(lines, h):
    """Full-height gutters with several rows of evidence on both sides."""
    if len(lines) < 4:
        return ()
    boxes = sorted(line.box for line in lines)
    right = boxes[0][2]
    cuts = []
    for i, box in enumerate(boxes[1:], 1):
        if box[0]-right >= .52*h and 2 <= i <= len(boxes)-2:
            cuts.append((right+box[0])//2)
        right = max(right, box[2])
    return tuple(cuts)


def _anchors(rows, lines, h):
    """Infer left-aligned cell starts only when several rows agree."""
    groups = []
    for x, i in sorted((lines[j].box[0], i) for i, row in enumerate(rows) for j in row[1]):
        if not groups or x-groups[-1][0] > .8*h:
            groups.append([x, set()])
        groups[-1][1].add(i)
    starts = [x for x, ids in groups if len(ids) >= max(2, .40*len(rows))]
    if len(starts) < 2:
        return ()
    return tuple(max(1, int(x-.5*h)) for x in starts[1:])


def _detect(lines, rows, requested, cuts):
    if not lines:
        return ("text" if requested == "auto" else requested), cuts
    h = median(_height(i.box) for i in lines)
    if requested in ("code", "text"):
        return requested, ()
    gaps = cuts or _gaps(lines, h)
    if requested == "columns":
        return requested, gaps
    anchors = _anchors(rows, lines, h)
    if requested == "table":
        return requested, cuts or anchors or gaps
    if len(rows) >= 3 and gaps:
        # Broad, dense strips of prose suggest columns. Short aligned cells
        # favor row-major order. Ambiguous layouts need a caller override.
        parts = [[] for _ in range(len(gaps)+1)]
        for line in lines:
            parts[bisect_right(gaps, line.box[0])].append(line)
        if all(len(part) >= 3 and median(len(x.text) for x in part) >= 18
               and median(x.box[2]-x.box[0] for x in part) >= 7*h for part in parts):
            return "columns", gaps
    if sum(bool(_PY.search(r[2].strip())) for r in rows) >= 2:
        return "code", ()
    if len(rows) >= 3 and (anchors or gaps) and sum(len(r[1]) >= 2 for r in rows) >= .60*len(rows):
        return "table", cuts or anchors or gaps
    return "text", ()


def _cell(cuts, box):
    # Recognition padding may extend just over a ruling. A point a short
    # distance into the word is stabler than the left edge or the midpoint.
    inset = min((box[2]-box[0])/2, .38*_height(box))
    return bisect_right(cuts, box[0]+inset)


def _symbols(text):
    # Do not rewrite a line containing a quoted literal or a comment.
    if any(c in text for c in "'\"#"):
        return text
    text = text.translate(str.maketrans("（）：，＝［］", "():,=[]"))
    if re.match(r"^for\s+•\s+\w+\s+in\s+", text):
        return re.sub(r"^for\s+•\s+", "for ", text)
    if text.split() and keyword.iskeyword(text.split()[0]):
        return text
    return re.sub(r"^([a-zA-Z_]\w*)\s+•\s+(?=\S)", r"\1 = ", text)


def _code(entries, protected, pitch, flags):
    if not entries:
        return ""
    base = min(box[0] for box, _ in entries)
    if pitch is None:
        estimates = [(b[2]-b[0])/len(s) for b, s in entries if len(s) >= 8]
        pitch = median(estimates) if estimates else .53*median(_height(b) for b, _ in entries)
    result = []
    for i, (box, text) in enumerate(entries):
        level = (box[0]-base)/(4*pitch)
        indent = max(0, min(20, round(level)))
        if abs(level-indent) > .28:
            flags.append("uncertain-indent-"+str(i))
        original = text
        if not any(_intersects(box, b) for b in protected):
            text = _symbols(text)
            if re.search(r"(?:^| )[\w.]+\s+(?:-|--|•)\s+", text):
                flags.append("ambiguous-operator-"+str(i))
            if text != original:
                flags.append("check-symbol-"+str(i))
        result.append(" "*(indent*4)+text)
    return "\n".join(result)


def _han_subset(req, candidate, score):
    """Keep the first reading except for supported, isolated Han differences."""
    from .chinese import tables, _GUARD
    source = req.original
    if (req.reason != "weak" or not _HAN.search(source) or score < .88
            or score < req.confidence + .04 or max(len(candidate), len(source)) > 1024):
        return source
    matcher = SequenceMatcher(None, source, candidate, autojunk=False)
    if matcher.ratio() < .72:
        return source
    lex, shapes = tables()
    result = list(source)
    for tag, i, end, j, stop in matcher.get_opcodes():
        if tag != "replace" or end-i != 1 or stop-j != 1:
            continue
        a, b = source[i], candidate[j]
        if not (_HAN.fullmatch(a) and _HAN.fullmatch(b)) or a in _GUARD or b in _GUARD:
            continue
        if b not in shapes.get(a, "") and a not in shapes.get(b, ""):
            continue
        for step in (-1, 1):
            if not (0 <= i+step < len(source) and 0 <= j+step < len(candidate)):
                continue
            c = source[i+step]
            if c != candidate[j+step] or not _HAN.fullmatch(c):
                continue
            old, new = (a+c, b+c) if step > 0 else (c+a, c+b)
            if old not in lex and lex.get(new, 0) >= 500:
                result[i] = b
    return "".join(result)


def _fragment(req, candidate, score):
    """Only in opt-in recovery, when the first read covers little of a long Han row."""
    if (req.reason != "partial" or req.confidence is None or req.confidence >= .82
            or score < .89 or not 12 <= len(candidate) <= 512
            or not candidate.isprintable() or "\ufffd" in candidate):
        return False
    original = "".join(c for c in req.original if c.isalnum())
    width = req.box[2]-req.box[0]
    if (not original or len(original) > .40*sum(c.isalnum() for c in candidate)
            or len(_HAN.findall(candidate)) < 8 or not _HAN.search(original)
            or width < 12*_height(req.box)):
        return False
    if any(c.isdigit() or c in "/\\@_:" for c in req.original):
        return False
    # Require physical room for the proposed length, even with narrow Latin text.
    return sum(c.isalnum() for c in candidate) <= 2.5*width/_height(req.box)


def _proposals(lines, rows, bands, protected, mode):
    requests = _requests(lines, rows, bands, protected)
    if mode == "auto":
        # Rank uncertain long Chinese rows ahead of isolated tiny fragments.
        requests.sort(key=lambda item: (item[0], item[1] if item[0] != 2 else
                      -(1-item[1])*min(len(item[-1].original), 70)**.5))
    return requests


def review_page(lines, *, kind="auto", dividers=(), bands=(), retry=None, mode="auto",
                max_retries=3, protected_boxes=(), character_width=None):
    """One horizontal page. Use explicit kind and cuts for ambiguous layouts.

    mode='gaps' skips low-score repeats, 'auto' includes short-height Han
    lines, 'full' also checks other weak lines. 'off' never calls the reader.
    """
    lines = tuple(lines)
    if kind not in _KINDS or mode not in ("off", "gaps", "auto", "full", "recover"):
        raise ValueError("Invalid page kind or retry mode")
    if any(not isinstance(x, OCRLine) for x in lines):
        raise ValueError("Expected OCRLine objects")
    if type(max_retries) is not int or max_retries < 0 or (retry is not None and not callable(retry)):
        raise ValueError("Invalid retry budget or reader")
    if character_width is not None and (type(character_width) not in (int, float)
            or not isfinite(character_width) or character_width < 1):
        raise ValueError("Expected a positive character width in pixels")
    cuts = tuple(dividers)
    if (any(type(x) is not int or x <= 0 for x in cuts) or cuts != tuple(sorted(set(cuts)))
            or len(cuts) > 64 or (cuts and kind in ("text","code"))):
        raise ValueError("Use increasing positive x dividers for columns or tables")
    if cuts and kind == "auto":
        raise ValueError("Specify columns or table when supplying dividers")
    protected = tuple(_box(x) for x in protected_boxes)
    bands = sorted((_box(x) for x in bands), key=_center)
    if any(a[3] > b[1] for a, b in zip(bands, bands[1:])):
        raise ValueError("Bands must be vertically disjoint")
    raw = "\n".join(x.text for x in lines)
    rows = list(_rows(lines))
    flags = []
    selected, cuts = _detect(lines, rows, kind, cuts)
    cells = ()
    decisions = []
    if selected in ("columns", "table"):
        if not cuts:
            flags.append("unresolved-divider")
        if any(x.box[0]+.38*_height(x.box) < cut < x.box[2]-.38*_height(x.box) for cut in cuts for x in lines):
            flags.append("crossing-box")
    if selected == "columns":
        groups = [[] for _ in range(len(cuts)+1)]
        for i, x in enumerate(lines):
            groups[bisect_right(cuts, x.box[0])].append(i)
        entries = []
        order = []
        for group in groups:
            for _, ids, text, _ in _rows([lines[j] for j in group]):
                entries.append(text)
                order.append(tuple(group[j] for j in ids))
        text = ordered = "\n".join(entries)
    elif selected == "table":
        order = [row[1] for row in rows]
        matrix = []
        for ids in order:
            fields = [[] for _ in range(len(cuts)+1)]
            for j in ids:
                fields[_cell(cuts, lines[j].box)].append(lines[j].text)
            matrix.append(tuple(" ".join(field) for field in fields))
        cells = tuple(matrix)
        text = ordered = "\n".join("\t".join(row) for row in cells)
    else:
        order = [row[1] for row in rows]
        ordered = "\n".join(r[2] for r in rows)
        entries = [(r[0], r[2]) for r in rows]
        used = weak = 0
        for _, _, _, index, request in _proposals(lines, rows, bands, protected, mode):
            if request.reason == "weak":
                auto = (selected == "text" and len(_HAN.findall(request.original)) >= 4
                        and _height(request.box) <= 14 and weak < 2 and used == weak)
                if mode != "full" and not (mode in ("auto", "recover") and auto):
                    decisions.append(RetryDecision(request, "review"))
                    continue
            if mode == "off" or retry is None or used >= max_retries:
                decisions.append(RetryDecision(request, "review" if retry is None else "deferred"))
                continue
            used += 1
            weak += request.reason == "weak"
            try:
                value, score = retry(request)
                _score(score)
                if not isinstance(value, str):
                    raise ValueError("Expected text")
            except Exception:
                decisions.append(RetryDecision(request, "failed"))
                continue
            ok = _accept(request, value, score)
            if not ok and selected == "text" and mode == "recover" and _fragment(request, value, score):
                flags.append("verify-fragment-"+str(index))
                ok = True
            applied = value
            if not ok and selected == "text":
                applied = _han_subset(request, value, score)
                ok = applied != request.original
                if ok:
                    flags.append("partial-han-"+str(index))
            decisions.append(RetryDecision(request, "suggestion" if ok else "review", value, score))
            if ok:
                if index is None:
                    entries.append((request.box, applied))
                else:
                    entries[index] = (entries[index][0], applied)
        entries.sort(key=lambda x: _center(x[0]))
        text = (_code(entries, protected, character_width, flags) if selected == "code"
                else "\n".join(row[1] for row in entries))
    return PageResult(raw, ordered, text, selected, tuple(order), cuts, cells,
                      tuple(decisions), tuple(flags))
