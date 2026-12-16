"""Bounded, text-only preview for isolated HTML tables emitted by OCR."""
import html
import re

# Only simple layout metadata is supported. Never render, execute or fetch markup.
_TABLE = re.compile(r"<table\b", re.I)
_TOKEN = re.compile(r"<(/?)(table|thead|tbody|tfoot|tr|td|th)([^<>]{0,256})>", re.I)
_ATTR = re.compile(r"""\s+([A-Za-z]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([0-9]+))""")
_ENTITY = re.compile(r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,30});")
_SECTIONS = {"thead": 1, "tbody": 2, "tfoot": 3}
_MAX_ROWS, _MAX_COLS = 128, 64


def _attributes(tag, raw):
    attrs = {}
    end = 0
    while end < len(raw.rstrip()):
        match = _ATTR.match(raw, end)
        if not match:
            raise ValueError
        key = match[1].lower()
        value = next(v for v in match.groups()[1:] if v is not None)
        if key in attrs:
            raise ValueError
        if key in ("colspan", "rowspan") and tag in ("th", "td"):
            if not re.fullmatch(r"[1-9][0-9]{0,2}", value):
                raise ValueError
            attrs[key] = int(value)
        elif key in ("border", "cellspacing", "cellpadding") and tag == "table":
            if not re.fullmatch("[0-9]{1,3}", value):
                raise ValueError
            attrs[key] = value
        elif key in ("class", "align", "scope") and re.fullmatch(r"[\w -]{1,96}", value):
            attrs[key] = value
        else:
            raise ValueError
        end = match.end()
    return attrs


def _cell(data):
    def entity(match):
        raw = match[0]
        if raw[1] != "#" and raw[1:] not in html.entities.html5:
            return raw
        decoded = html.unescape(raw)
        if not decoded or "\ufffd" in decoded or any(ord(c) < 32 for c in decoded):
            raise ValueError
        return decoded

    if "<" in data or "\x00" in data:
        raise ValueError
    return " ".join(_ENTITY.sub(entity, data).split())


def _expand(rows):
    """Leave blank placeholders for covered cells instead of duplicating values."""
    grid = []
    pending = {}
    width = None
    for i, row in enumerate(rows):
        values = {col: "" for col, end in pending.items() if end > i}
        pos = 0
        for text, span, depth in row:
            while pos in values:
                pos += 1
            if pos + span > _MAX_COLS or i + depth > len(rows):
                raise ValueError
            for j in range(pos, pos + span):
                if j in values:
                    raise ValueError
                values[j] = text if j == pos else ""
                pending[j] = i + depth
            pos += span
        if width is None:
            width = len(values)
        if width < 2 or set(values) != set(range(width)):
            raise ValueError
        grid.append([values[k] for k in range(width)])
    return grid


def _parse(text):
    if len(text) > 131072:
        raise ValueError
    stack, rows = [], []
    opened = False
    section = cursor = 0
    for match in _TOKEN.finditer(text):
        data = text[cursor:match.start()]
        cursor = match.end()
        end, tag, raw = match.groups()
        tag = tag.lower()
        parent = stack[-1][0] if stack else ""
        if data.strip() and parent not in ("td", "th"):
            raise ValueError
        if end:
            if tag != parent or raw.strip():
                raise ValueError
            _, attrs = stack.pop()
            if tag in ("td", "th"):
                rows[-1].append((_cell(data), attrs.get("colspan", 1), attrs.get("rowspan", 1)))
            elif tag == "tr" and not rows[-1]:
                raise ValueError
            continue
        if tag == "table":
            if opened or parent:
                raise ValueError
            opened = True
        elif tag in _SECTIONS:
            rank = _SECTIONS[tag]
            if parent != "table" or rank < section or (rank == section and tag != "tbody"):
                raise ValueError
            section = rank
        elif tag == "tr":
            if parent not in ("table", *_SECTIONS) or len(rows) >= _MAX_ROWS:
                raise ValueError
            rows.append([])
        elif parent != "tr" or len(rows[-1]) >= _MAX_COLS:
            raise ValueError
        stack.append((tag, _attributes(tag, raw)))
    if not opened or stack or text[cursor:].strip() or len(rows) < 2:
        raise ValueError
    return _expand(rows)


def _row_rules(frame, count):
    """Allow grids with either an outer frame or bottom rules alone."""
    import cv2
    import numpy as np
    from .mixed_page import _runs

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if h < count * 5 or w < 40:
        return False
    # Exclude light header fills while retaining antialiased rules.
    ink = (gray < 226 if np.median(gray) >= 128 else gray > 30).astype("uint8")
    line = np.ones((1, max(32, w // 2)), "uint8")
    rules = cv2.morphologyEx(ink, cv2.MORPH_OPEN, line)
    bands = _runs(rules.any(axis=1), 2)
    if len(bands) not in (count, count+1):
        return False
    if any(b-a > max(4, h // (count*4)) for a, b in bands):
        return False
    return all(c-b >= 3 for (_, b), (c, _) in zip(bands, bands[1:]))


def html_table_preview(frame, text):
    """Return None for ordinary text. Retain uncertain input verbatim for review."""
    if not _TABLE.search(text):
        return None
    try:
        rows = _parse(text.strip())
    except ValueError:
        return text, ("check-table-markup",)
    if not _row_rules(frame, len(rows)):
        return text, ("check-table-markup",)
    return "\n".join("\t".join(row) for row in rows), ("html-table-preview",)
