"""Conservative row previews using observed cell positions or table markup."""
import re

from .html_table import html_table_preview


def _edge_grid(header, body, height):
    """Match sparse cells by a consistent left or right edge, never by rank."""
    from statistics import median

    def center(cell):
        return (cell.box[1]+cell.box[3])/2

    columns = [[] for _ in header]
    edges = [{0, 2} for _ in header]
    for cell in body:
        matches = []
        for j, head in enumerate(header):
            common = {e for e in (0, 2) if abs(head.box[e]-cell.box[e]) <= .75*height}
            if common:
                matches.append((j, common))
        if len(matches) != 1:
            return None
        j, common = matches[0]
        edges[j].intersection_update(common)
        if not edges[j]:
            return None
        columns[j].append(cell)
    # Numeric columns determine the row heights. Use the union of their
    # positions so a missing value never shifts a later cell into its slot.
    def numeric(column):
        numbers = sum(bool(re.match(r"^\s*[+−-]?\d", c.text)) for c in column)
        return numbers >= max(2, len(column)*.65)

    positions = sorted(center(c) for column in columns if numeric(column) for c in column)
    bands = []
    for value in positions:
        if not bands or value-bands[-1][0] > .75*height:
            bands.append([])
        bands[-1].append(value)
    if not 2 <= len(bands) <= 128:
        return None
    centers = [median(band) for band in bands]
    if any(b-a < 1.35*height for a,b in zip(centers, centers[1:])):
        return None
    grid = [[[] for _ in header] for _ in centers]
    for j, column in enumerate(columns):
        for cell in column:
            y = center(cell)
            i = min(range(len(centers)), key=lambda k: abs(y-centers[k]))
            if abs(y-centers[i]) > 1.25*height:
                return None
            grid[i][j].append(cell)
        if sum(bool(row[j]) for row in grid) < max(2, len(grid)*.5):
            return None

    out = ["\t".join(c.text for c in header)]
    for y, row in zip(centers, grid):
        if sum(bool(cell) for cell in row) < 2:
            return None
        right = None
        for j, group in enumerate(row):
            if not group:
                continue
            if right is not None and min(c.box[0] for c in group)-right < height:
                return None
            right = max(c.box[2] for c in group)
            if abs(median(map(center,group))-y) > .75*height:
                return None
            if len(group) > 1:
                # Only a two-line label can wrap. Do not glue numbers together.
                if (j != 0 or len(group) != 2 or 0 not in edges[j]
                        or center(group[1])-center(group[0]) < height
                        or any(not any(ch.isalpha() for ch in c.text) for c in group)):
                    return None
        out.append("\t".join(" ".join(c.text for c in group) for group in row))
    return out


def aligned_table_preview(lines, text):
    """Read aligned numeric grids by row. Keep cell text and the raw OCR intact."""
    from bisect import bisect_right
    from statistics import median

    if not 9 <= len(lines) <= 1024 or text != "\n".join(line.text for line in lines):
        return None
    height = median(line.box[3] - line.box[1] for line in lines)
    if not any(a.box[1] > b.box[1] + height for a, b in zip(lines, lines[1:])):
        return None  # The reader already used top-to-bottom order.

    def y(line):
        return (line.box[1] + line.box[3]) / 2

    def x(line):
        return line.box[0]

    # A short caption may precede a header of at least three distinct cells.
    body = sorted(lines, key=y)
    title = []
    for attempt in range(2):
        if not body:
            return None
        top = y(body[0])
        header = sorted([line for line in body if y(line)-top <= .55*height], key=x)
        body = body[len(header):]
        if len(header) >= 3 and all(any(c.isalpha() for c in line.text) for line in header):
            break
        if attempt or len(header) > 4:
            return None
        title.append(" ".join(line.text for line in header))
    if not 3 <= len(header) <= 12 or not body:
        return None
    anchors = list(map(x, header))
    if any(x(b)-x(a) < 3*height or b.box[0]-a.box[2] < height
           for a,b in zip(header, header[1:])):
        return None
    if y(body[0])-top < height:
        return None

    aligned = _edge_grid(header, body, height)
    if aligned is not None:
        return "\n".join(title+aligned)

    # Use a column of numbers to locate row centers. This accommodates a
    # two-line label next to a vertically centered value without guessing
    # any missing number. Reject ambiguous or overlapping column boundaries.
    columns = [[] for _ in header]
    for line in body:
        col = bisect_right(anchors,x(line)+.6*height)-1
        if col < 0 or (col+1 < len(anchors) and line.box[2] >= anchors[col+1]):
            return None
        columns[col].append(line)
    centers = []
    for column,left in zip(columns,anchors):
        aligned = [cell for cell in column if abs(x(cell)-left) <= .6*height]
        numbers = sum(bool(re.match(r"^\s*[+−-]?\d",cell.text)) for cell in aligned)
        if numbers < 2 or numbers < .65*len(aligned):
            continue
        ys = list(map(y,aligned))
        if any(b-a < 1.35*height for a,b in zip(ys,ys[1:])):
            continue
        if len(ys) > len(centers):
            centers = ys
    if not 2 <= len(centers) <= 128:
        return None
    rows = [[[] for _ in header] for _ in centers]
    for col,column in enumerate(columns):
        for line in column:
            row = min(range(len(centers)),key=lambda i:abs(y(line)-centers[i]))
            if abs(y(line)-centers[row]) > 1.25*height:
                return None
            rows[row][col].append(line)

    output = ["\t".join(cell.text for cell in header)]
    for row,center in zip(rows,centers):
        if sum(bool(cell) for cell in row) < 3:
            return None
        values = []
        for cell,left in zip(row,anchors):
            if cell:
                if abs(min(map(x,cell))-left) > .6*height:
                    return None
                if abs(median(map(y,cell))-center) > .55*height:
                    return None
                if max(map(y,cell))-min(map(y,cell)) < .55*height:
                    cell.sort(key=x)
                elif len(cell)!=2 or abs(x(cell[1])-left) > .6*height:
                    return None
            values.append(" ".join(line.text for line in cell))
        output.append("\t".join(values))
    return "\n".join(title+output)


def _grid(frame, rows, columns):
    """Check for actual horizontal and vertical borders, including intersections."""
    import cv2
    import numpy as np
    from .mixed_page import _runs

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if h < 6 * rows or w < 8 * columns:
        return False
    # A downsampled one-pixel border can be much lighter than text.
    ink = (gray < 238 if np.median(gray) >= 128 else gray > 30).astype("uint8")
    horizontal = cv2.morphologyEx(ink, cv2.MORPH_OPEN,
                                  np.ones((1, max(24, w // 4)), "uint8"))
    lines = _runs(horizontal.any(axis=1), 2)
    if len(lines) != rows + 1 or any(c-b < 4 for (_, b), (c, _) in zip(lines, lines[1:])):
        return False
    spans = [np.flatnonzero(horizontal[a:b].any(axis=0)) for a, b in lines]
    start, end = max(s[0] for s in spans), min(s[-1] for s in spans)
    if end - start < w // 4 or any(s[0] < start-3 or s[-1] > end+3 for s in spans):
        return False
    body = ink[lines[0][0]:lines[-1][1], max(0, start-2):end+3]
    borders = _runs(body.mean(axis=0) >= .9, 2)
    return (len(borders) == columns + 1 and borders[0][0] <= 4
            and borders[-1][1] >= body.shape[1]-4
            and all(c-b >= 4 for (_, b), (c, _) in zip(borders, borders[1:])))


# A dash at the start of a number may be a minus sign, a bullet or a
# literal hyphen. A text-only pass cannot recover the intended code point.
_SIGN = re.compile(r"(?<![\w./:−\-–—])[-‐‑–—](?=[ \t]?(?:[0-9]|\.[0-9]))")


def page_preview(frame, text):
    """Keep ambiguous numeric signs for visual review without changing them."""
    table = html_table_preview(frame, text)
    preview, flags = table if table is not None else _table_preview(frame, text)
    if not flags and "$" in text:
        preview, flags = _plain_grid(frame, text)
    if _SIGN.search(preview):
        flags += ("check-numeric-dash",)
    return preview, flags


# Limit conversions to complete math cells in a visually confirmed grid.
# Never evaluate markup or invent the length of a dash from numeric context.
_NUMBER = r"[+−-]?\d+(?:\.\d+)?"
_MEASURE = re.compile(
    r"(" + _NUMBER + r")\s*\\text\{\s*(mm|cm|km|m|nm|kg|V|mV|A|mA|W|N|s|Hz|L|mL)\s*\}"
    r"(?:\s*\^(?:([23])|\{([23])\}))?"
)
_RELATION = re.compile(r"([A-Za-z]|" + _NUMBER + r")\s*\\(leq?|geq?)\s*(" + _NUMBER + r")")
_PAIR = re.compile(r"(" + _NUMBER + r")\s*\\(times|pm)\s*(" + _NUMBER + r")")


def _math_cell(cell):
    if not (cell.startswith("$") and cell.endswith("$") and cell.count("$") == 2):
        return cell
    expr = cell[1:-1].strip()
    measure = _MEASURE.fullmatch(expr)
    if measure:
        number, unit, power, braced = measure.groups()
        return number + " " + unit + {None: "", "2": "²", "3": "³"}[power or braced]
    match = _RELATION.fullmatch(expr) or _PAIR.fullmatch(expr)
    if match:
        a, op, b = match.groups()
        symbol = {"le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "times": "×", "pm": "±"}[op]
        return f"{a} {symbol} {b}"
    return cell


def _math_preview(cells):
    # A lone formula can be literal source text. Require repeated evidence
    # and do not convert tables that teach markup.
    if any(re.search(r"(?i)\b(?:latex|tex|literal|syntax|markup|source|code|command)\b", c)
           for row in cells for c in row):
        return cells, False
    updated = [[_math_cell(c) for c in row] for row in cells[2:]]
    changes = sum(a != b for a, b in zip(updated, cells[2:]))
    return (cells[:2] + updated, True) if changes >= 2 else (cells, False)


def _table_preview(frame, text):
    """Only remove structural pipes and alignment syntax from one matching grid."""
    if "|" not in text or "---" not in text or "\x60\x60\x60" in text:
        return text, ()
    lines = text.splitlines(keepends=True)
    indices = [i for i, s in enumerate(lines) if s.strip().startswith("|")
               and s.strip().endswith("|") and s.count("|") >= 3]
    if not 3 <= len(indices) <= 65 or indices[-1]-indices[0]+1 != len(indices):
        return text, ()
    block = lines[indices[0]:indices[-1]+1]
    cells = [[s.strip() for s in line.strip()[1:-1].split("|")] for line in block]
    n = len(cells[0])
    if (not 2 <= n <= 32 or any(len(row) != n for row in cells)
            or not all(re.fullmatch(r":?-{3,}:?", s) for s in cells[1])):
        return text, ()
    if (any("\\|" in s or "\x60" in s for s in block)
            or not _grid(frame, len(cells)-1, n)):
        return text, ("check-table-markup",)
    cells, converted = _math_preview(cells)
    plain = ["\t".join(row) + original[len(original.rstrip("\r\n")):]
             for i, (row, original) in enumerate(zip(cells, block)) if i != 1]
    lines[indices[0]:indices[-1]+1] = plain
    flags = ("table-format-preview",)
    if converted:
        flags += ("math-cell-preview",)
    return "".join(lines), flags


_SPACING = re.compile(r"\\[,;!]")
_DEGREE = re.compile(r"\\mathrm\{\s*\^\\circ\s*([CF])\s*\}")
_UNIT = re.compile(r"\\(?:text|mathrm)\{\s*(mm|cm|km|m|nm|kg|V|mV|A|mA|W|N|s|Hz|L|mL)\s*\}$")
_INLINE = re.compile(r"\$([^$\r\n]{1,96})\$")


def _plain_formula(m):
    expr = _SPACING.sub(" ", m[1]).strip()
    degree = _DEGREE.search(expr)
    unit = _UNIT.search(expr)
    suffix = ""
    if degree and degree.end() == len(expr):
        suffix = " °" + degree[1]
        expr = expr[:degree.start()].strip()
    elif unit:
        suffix = " " + unit[1]
        expr = expr[:unit.start()].strip()
    if suffix and re.fullmatch(_NUMBER, expr):
        return expr + suffix
    pair = _PAIR.fullmatch(expr)
    if pair:
        return _math_cell("$" + expr + "$") + suffix
    if not suffix:
        return _math_cell(m[0])
    return m[0]


def _plain_grid(frame, text):
    """Some readers emit table rows as flat prose, with inline TeX values."""
    if (text.count("$") < 4 or "|" in text or "\x60" in text
            or re.search(r"(?i)\b(?:latex|tex|literal|syntax|markup|source|code|command)\b", text)):
        return text, ()
    lines = text.splitlines(keepends=True)
    if len(lines) > 128:
        return text, ()
    changed = {}
    for i, line in enumerate(lines):
        if line.count("$") != 2:
            continue
        candidate = _INLINE.sub(_plain_formula, line)
        if candidate != line:
            changed[i] = candidate
    if len(changed) < 2:
        return text, ()
    # Match continuous rows of uniform width, including a header. Treat
    # each math expression as one cell. Reject ambiguous row boundaries.
    sizes = [len(_INLINE.sub("x", line).split()) for line in lines]
    columns = sizes[min(changed)]
    if not 2 <= columns <= 12 or any(sizes[i] != columns for i in changed):
        return text, ("check-math-markup",)
    # The first or last cell in a table need not be a formula. Count all
    # adjacent lines, stopping at a blank or a line shorter than one row.
    first, last = min(changed)-1, max(changed)
    while first > 0 and sizes[first-1] >= columns:
        first -= 1
    while last+1 < len(sizes) and sizes[last+1] >= columns:
        last += 1
    if first < 0 or sizes[first] != columns or any(n < columns for n in sizes[first:last+1]):
        return text, ("check-math-markup",)
    if not _grid(frame, last-first+1, columns):
        return text, ("check-math-markup",)
    for i, updated in changed.items():
        lines[i] = updated
    return "".join(lines), ("math-cell-preview",)
