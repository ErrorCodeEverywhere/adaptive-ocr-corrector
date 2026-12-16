"""Bounded local retries for a tight crop of a light English table."""
from dataclasses import dataclass
import re
import unicodedata

from .image import _frame, _LIMIT


@dataclass(frozen=True)
class TableCell:
    row: int
    column: int
    box: tuple
    text: str
    occupied: bool
    verified: bool = False


@dataclass(frozen=True)
class TableResult:
    raw: str
    text: str
    plan: object
    cells: tuple
    retries: int
    decision: str
    review_required: bool
    warnings: tuple


def _rules(gray):
    """Locate nearly continuous rules, combining double borders and antialiasing."""
    import numpy as np
    threshold = max(.78, min(.92, 1 - 5/len(gray)))
    at = np.flatnonzero((gray < 218).mean(axis=0) >= threshold)
    if not len(at):
        return []
    ranges = np.split(at, np.flatnonzero(np.diff(at) > 3) + 1)
    if any(len(g) > 8 for g in ranges):
        return []
    return [(int(g[0]), int(g[-1])+1) for g in ranges]


def _grid(frame):
    import cv2
    import numpy as np
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    h,w = gray.shape
    if w < 46 or h < 10:
        return []
    # A valid outer rule must begin in the first six columns. Check that
    # inexpensive necessary condition before scanning a full prose crop.
    threshold = max(.78, min(.92, 1 - 5/h))
    if not ((gray[:, :6] < 218).mean(axis=0) >= threshold).any():
        return []
    xs,ys = _rules(gray),_rules(gray.T)
    if not (3 <= len(xs) <= 33 and 2 <= len(ys) <= 33):
        return []
    if max(xs[0][0],w-xs[-1][1],ys[0][0],h-ys[-1][1]) > 5:
        return []
    cells = []
    for row, (top,bottom) in enumerate(zip(ys,ys[1:])):
        for col, (left,right) in enumerate(zip(xs,xs[1:])):
            x,y,u,v = left[1],top[1],right[0],bottom[0]
            if u-x < 8 or v-y < 6:
                return []
            region = gray[y:v,x:u]
            # Suppress light backgrounds and grid remnants, not isolated digits.
            ink = region < min(190, int(np.percentile(region,85))-40)
            rows = np.flatnonzero(ink.any(axis=1))
            cols = np.flatnonzero(ink.any(axis=0))
            if len(rows)<2 or len(cols)<2:
                cells.append(((row,col),(x,y,u,v),None,0))
                continue
            tight = (x+int(cols[0]), y+int(rows[0]), x+int(cols[-1])+1, y+int(rows[-1])+1)
            lines = 1+int(np.count_nonzero(np.diff(rows)>2))
            cells.append(((row,col),(x,y,u,v),tight,lines))
    return cells


def _spaced_row(frame):
    """Infer a two-line row only when at least two wide gutters span both lines."""
    import cv2
    import numpy as np
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    h,w = gray.shape
    if h < 14 or w < h*5 or h > 180:
        return []
    # Exclude the narrow outer edge of a cropped row. A single horizontal
    # rule at the edge is common even when vertical rules are absent.
    margin = max(1,min(3,h//14))
    inner = gray[margin:-margin]
    ink = inner < min(175,int(np.median(inner))-55)
    ys = np.flatnonzero(ink.any(axis=1))
    if not len(ys):
        return []
    lines = np.split(ys,np.flatnonzero(np.diff(ys)>max(1,h//22))+1)
    if len(lines)!=2 or any(len(x)<max(3,h//8) for x in lines):
        return []
    space = np.flatnonzero(~ink.any(axis=0))
    gaps = np.split(space,np.flatnonzero(np.diff(space)>1)+1)
    cuts = [int((g[0]+g[-1])//2) for g in gaps
            if len(g)>=max(10,h*.62) and g[0]>0 and g[-1]<w-1]
    if not 2 <= len(cuts) <= 7:
        return []
    cells = []
    for i,(x,u) in enumerate(zip([0]+cuts,cuts+[w])):
        mask = ink[:,x:u]
        if np.count_nonzero(mask[lines[0]])<5:
            return []
        count = 2 if np.count_nonzero(mask[lines[1]])>=5 else 1
        ys,xs = np.nonzero(mask)
        tight = (int(xs.min()+x), int(ys.min()+margin),
                 int(xs.max()+x+1), int(ys.max()+margin+1))
        cells.append(((0,i),(x,margin,u,h-margin),tight,count))
    if not any(c[3]==2 for c in cells[:-1]) or all(c[3]==2 for c in cells):
        return []
    return cells


def _restore_wrap(raw, cells, grid):
    """Move one alphabetic continuation only if all other reading order agrees.

    The raw punctuation and digits survive verbatim. Never synthesize a token
    from an unruled column. Ignore math layout markers only for comparison.
    """
    if not raw.isascii() or len(raw)>4096 or len(cells)>8 or grid[-1][0][0]:
        return None

    def key(s):
        return re.sub(r"[\s$_{}]", "", s)

    candidate = key(_render(cells))
    if candidate == key(raw):
        return None
    starts = list(re.finditer(r"\S+",raw))
    if len(starts)>256:
        return None
    options = set()
    for i, cell in enumerate(cells[:-1]):
        if grid[i][3]<2:
            continue
        value = cell.text.split()
        if len(value)<2 or not re.fullmatch("[a-zA-Z]{3,40}",value[-1]):
            continue
        tail = value[-1]
        # The detached word must occur exactly once, at a word boundary.
        matches = [m for m in starts if m[0]==tail]
        if len(matches)!=1:
            continue
        token = matches[0]
        prefix = key(" ".join(c.text for c in cells[:i])+" "+" ".join(value[:-1]))
        for m in starts:
            if m.start()>=token.start() or key(raw[:m.start()])!=prefix:
                continue
            proposed = (raw[:m.start()] + tail + " " + raw[m.start():token.start()]
                        + raw[token.end():].lstrip()).rstrip()
            if key(proposed)==candidate:
                options.add(proposed)
    return next(iter(options)) if len(options)==1 else None


def _key(s):
    return "".join(unicodedata.normalize("NFC",s).split()).translate(
        str.maketrans("‘’“”", "''\"\""))


def _omitted(raw, parts):
    """Find a unique ordered subsequence of whole cells matching the first pass."""
    target = _key(raw)
    if not target:
        return tuple(range(len(parts)))
    paths = {0: ()}
    for i, word in enumerate(parts):
        token = _key(word)
        nxt = {}
        for pos, omitted in paths.items():
            def add(end, path):
                nxt[end] = path if end not in nxt else None
            add(pos, None if omitted is None else omitted+(i,))
            if target.startswith(token,pos):
                add(pos+len(token),omitted)
        paths = nxt
    return paths.get(len(target))


def _interleaved(cells):
    """Compare the full reading against a line-major traversal of each row."""
    from itertools import groupby, zip_longest
    parts = []
    for _,row in groupby(cells, key=lambda c:c.row):
        for line in zip_longest(*(c.text.splitlines() for c in row),fillvalue=""):
            parts.extend(line)
    return _key("".join(parts))


def _render(cells):
    from itertools import groupby
    return "\n".join("\t".join(" ".join(c.text.split()) for c in row)
                     for _,row in groupby(cells,key=lambda c:c.row))


def _second(crop):
    import cv2
    h,w = crop.shape[:2]
    if (3*w+48)*(3*h+48)>_LIMIT:
        raise ValueError("Verification crop exceeds pixel limit")
    zoom = cv2.resize(crop,(3*w,3*h),interpolation=cv2.INTER_CUBIC)
    return cv2.copyMakeBorder(zoom,24,24,24,24,cv2.BORDER_CONSTANT,value=(255,255,255))


def _recover(frame, first, read, limit, *, smart=False):
    from dataclasses import replace
    raw = first.raw
    attempts = 0
    cells = []

    def finish(reason, preview=None, flag=False):
        warning = ("table-"+reason,) if flag else ()
        return TableResult(raw, raw if preview is None else preview, first.plan, tuple(cells),
                           attempts, reason, flag or first.review_required,
                           tuple(first.warnings)+warning)

    if not limit:
        return finish("disabled")
    if getattr(first,"finish_reason","stop") != "stop":
        return finish("incomplete-input", flag=True)
    grid = _grid(frame)
    inferred = not grid
    if inferred:
        grid = _spaced_row(frame)
    if not grid:
        return finish("no-grid", flag=True)
    filled = [x for x in grid if x[2]]
    if not filled:
        return finish("no-ink", flag=True)
    if (grid[-1][0][0] == 0 and max(c[3] for c in filled)==1
            and len(raw.split()) >= len(filled)):
        return finish("single-line")
    if len(filled) > min(limit, 32):
        return finish("budget",flag=True)

    schedule = "retry"
    if smart:
        from .scheduler import _schedule, _prefix_covered
        schedule = _schedule(frame, raw, filled, inferred)
        if schedule == "skip":
            return finish("coverage-skip")

    def retry(box, verify=False):
        nonlocal attempts
        x,y,u,v = box
        crop = frame[y:v,x:u].copy()
        if verify:
            crop = _second(crop)
        attempts += 1
        result = read(crop,mode="direct" if verify else "enlarge")
        text = result.raw.strip()
        if (getattr(result,"finish_reason","stop") != "stop" or not text
                or len(text)>2048 or "repeated-output" in result.warnings
                or re.search(r"<(?:table|tr|td)\b",text,re.I)):
            return ""
        return text

    # In a multi-row grid the single-word wrap path is disabled. If the raw
    # string cannot start with any observed cell, each observed cell must be
    # missing. Each would cost a verification call. Line-major order is still
    # possible if the first visual line matches the start of the raw reading.
    check_budget = smart and grid[-1][0][0] > 0
    target = _key(raw) if check_budget else ""
    try:
        for (r,c),box,tight,_ in grid:
            if schedule == "probe" and box == filled[-1][1]:
                labels = [cell.text for cell in cells if cell.occupied]
                if _prefix_covered(frame, raw, filled, labels):
                    return finish("prefix-skip")
            text = retry(box) if tight else ""
            cells.append(TableCell(r,c,box,text,tight is not None))
            if tight and not text:
                return finish("inconclusive",flag=True)
            if check_budget and text:
                if target.startswith(_key(text)) or (attempts==1 and target.startswith(_key(text.splitlines()[0]))):
                    check_budget = False
                elif len(filled) + attempts > limit:
                    return finish("budget", flag=True)
        candidate = _render(cells)
        if _key(raw) == _key(candidate):
            return finish("unchanged")
        wrapped = _restore_wrap(raw,cells,grid)
        if wrapped:
            return finish("wrap-order",wrapped,True)
        if inferred:
            return finish("unruled-disagreement",flag=True)
        occupied = [i for i,c in enumerate(cells) if c.occupied]
        missing = _omitted(raw, [cells[i].text for i in occupied])
        if not missing:
            if raw.strip() and _key(raw) == _interleaved(cells):
                return finish("row-order", candidate, True)
            return finish("disagreement",flag=True)
        if attempts + len(missing) > limit:
            return finish("budget",flag=True)
        for j in missing:
            i = occupied[j]
            check = retry(grid[i][2],True)
            if not check or _key(check)!=_key(cells[i].text):
                return finish("unconfirmed",flag=True)
            cells[i] = replace(cells[i],verified=True)
        return finish("recovered",candidate,True)
    except (OSError, ValueError, RuntimeError, TimeoutError):
        return finish("retry-failed",flag=True)


def read_table(reader, source, *, max_retries=16, protected_boxes=(), smart=False):
    """Use one enlarged first pass, then the same engine on selected cell crops."""
    if type(smart) is not bool:
        raise ValueError("smart must be a boolean")
    if type(max_retries) is not int or not 0 <= max_retries <= 64:
        raise ValueError("Use a table retry budget from 0 to 64")
    if tuple(protected_boxes):
        raise ValueError("Redact protected information before table recognition")
    frame = _frame(source)
    first = reader.read(frame,mode="enlarge")
    return _recover(frame,first,reader.read,max_retries,smart=smart)
