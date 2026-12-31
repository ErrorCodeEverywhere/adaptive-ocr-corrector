"""Optional same-engine review of short labelled records and boxed numeric grids."""
from dataclasses import replace
import re
from statistics import median

from .image import _LIMIT

_FIELD = re.compile(r"([^\W_][\w .()/\-]{0,48}?)\s*[:：;]\s*(.{1,96})")
_ID = re.compile(r"(?:^|\s)(?:id|ref|serial|code|asset|batch|lot|tag|sku)$", re.I)
_CODE = re.compile(r"([A-Z]{1,10})([-:· ]?)([0-9]{2,16})")
_MEASURE = re.compile(r"([+−-]?\d+(?:[.,]\d+)?(?:[eE][+−-]?\d+)?)\s+([a-zA-ZµμΩ°%/²³]{1,12})")


def reconcile(original, alternatives):
    """Return one observed line, never splice a new number, sign or unit."""
    base = _FIELD.fullmatch(original)
    if not base:
        return original
    label, value = base.groups()
    for line in alternatives:
        other = _FIELD.fullmatch(line)
        if not other:
            continue
        key, new = other.groups()
        if key == label and _MEASURE.fullmatch(new):
            if value.replace(" ", "") == new.replace(" ", ""):
                return line
        if not _ID.search(key):
            continue
        a, b = _CODE.fullmatch(value), _CODE.fullmatch(new)
        if not a or not b or b[2] != "-":
            continue
        # Only a damaged label or separator may be repaired on a single
        # alternative. Keep the observed letters and digits in that case.
        if (a[1], a[3]) == (b[1], b[3]):
            if a[2] != "-" and (key == label or _near_label(label, key)):
                return line
            if _near_label(label, key) and (alternatives.count(line) >= 2 or
                                            (not _ID.search(label) and len(key) > len(label))):
                return line
        # Same label and structure, one substitution, two agreeing rereads.
        if (label == key and a[2] == "-" and len(value) == len(new)
                and len(a[1]) == len(b[1]) and alternatives.count(line) >= 2
                and sum(x != y for x, y in zip(value, new)) == 1):
            return line
    return original


def _near_label(a, b):
    if len(a) < 3 or abs(len(a)-len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    return any(a == b[:i]+b[i+1:] for i in range(len(b)))


def ordered_grid(lines):
    """Insert separators only for unambiguous columns in already ordered OCR."""
    if not 9 <= len(lines) <= 512:
        return None
    height = median(c.box[3]-c.box[1] for c in lines)
    rows = []
    for cell in lines:
        if "\t" in cell.text:
            return None
        y = (cell.box[1]+cell.box[3])/2
        if not rows or y - top > .6*height:
            if rows and y-top < .75*height:
                return None
            top = y
            rows.append([])
        row = rows[-1]
        if y < top-.45*height or (row and cell.box[0]-row[-1].box[2] < .6*height):
            return None
        row.append(cell)
    header = rows[0]
    if not 3 <= len(header) <= 12 or len(rows) < 3:
        return None
    if not all(any(c.isalpha() for c in v.text) for v in header):
        return None
    edges = [{0, 2} for _ in header]
    numeric = [0]*len(header)
    result = ["\t".join(c.text for c in header)]
    for row in rows[1:]:
        values = [""]*len(header)
        last = -1
        for cell in row:
            matches = []
            for j, head in enumerate(header):
                common = {e for e in (0, 2) if abs(cell.box[e]-head.box[e]) <= .75*height}
                if common:
                    matches.append((j, common))
            if len(matches) != 1:
                return None
            j, common = matches[0]
            edges[j].intersection_update(common)
            if j <= last or not edges[j]:
                return None
            last = j
            values[j] = cell.text
            if re.fullmatch(r"[+−-]?\d[\d,.]*%?", cell.text):
                numeric[j] += 1
        if len(row) < 2:
            return None
        result.append("\t".join(values))
    if sum(n >= max(2, (len(rows)-1)*.5) for n in numeric) < 2:
        return None
    return "\n".join(result)


def _pixels(frame, variant):
    import cv2
    import numpy as np
    scale = 2 if variant == "zoom" else 3
    image = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    if variant in ("zoom", "plain"):
        return image
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if np.median(gray) < 128:
        gray = 255-gray
    if variant == "contrast":
        gray = np.rint(255*(gray.astype(float)/255.)**1.65).astype("uint8")
    elif variant == "sharp":
        gray = cv2.addWeighted(gray, 1.8, cv2.GaussianBlur(gray, (0, 0), 1.35), -.8, 0)
    elif variant == "narrow":
        gray = cv2.resize(gray, None, fx=.8, fy=1, interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _space_label(line):
    """Suggest a space in a fused, unambiguous compound key, never the value."""
    from .windows_preview import _known
    field = _FIELD.fullmatch(line)
    if not field or not any(c.isdigit() for c in field[2]):
        return line
    key = field[1]
    if not re.fullmatch(r"[A-Z]?[a-z]{6,30}", key) or _known(key):
        return line
    splits = [i for i in range(3, len(key)-2)
              if _known(key[:i]) and _known(key[i:])]
    if len(splits) == 1 and key[splits[0]:] in ("code", "number", "type", "level", "value"):
        i = splits[0]
        return line[:i]+" "+line[i:]
    return line


def _record(text):
    lines = text.splitlines()
    if not 2 <= len(lines) <= 10 or any(len(s) > 160 or "\t" in s for s in lines):
        return False
    keys = [m[1] for line in lines if (m := _FIELD.fullmatch(line))]
    return len(keys) >= 2 and len(set(keys)) == len(keys) and any(c.isdigit() for c in text)


def _preview(first, text, warning):
    return replace(first, text=text, review_required=True,
                   warnings=tuple(dict.fromkeys((*first.warnings, warning))))


def _joined(first, other):
    """Allow only an observed join of two adjacent, vertically aligned boxes."""
    if not first.lines or first.raw != "\n".join(c.text for c in first.lines):
        return False
    lines = first.lines
    for i, (left, right) in enumerate(zip(lines, lines[1:])):
        if not left.text.endswith((":", "：")):
            continue
        a, b = left.box, right.box
        overlap = min(a[3], b[3])-max(a[1], b[1])
        if b[0] <= a[0] or overlap < .6*min(a[3]-a[1], b[3]-b[1]):
            continue
        text = [c.text for c in lines]
        text[i:i+2] = [left.text+" "+right.text]
        if other.splitlines() == text:
            return True
    return False


_PLAIN_QUANTITY = re.compile(r"([A-Za-z][A-Za-z ]{1,32}?)\s+([+−-]?\d+[.,]\d+\s*[A-Za-zµμΩ°%/²³]{1,12})")
_LOWER_CODE = re.compile(r"[a-z]{2,8}-[0-9]{2,16}")
_FREQUENCY = re.compile(r"[kMGT]?HZ")


def _plausible_change(original, candidate):
    src, near = _FIELD.fullmatch(original), _FIELD.fullmatch(candidate)
    if not src or not near or src[1].casefold() != near[1].casefold():
        return False
    a, b = _MEASURE.fullmatch(src[2]), _MEASURE.fullmatch(near[2])
    if not a or not b:
        return False
    if a[1] == b[1]:
        return bool(_FREQUENCY.fullmatch(a[2]) and b[2] == a[2][:-1]+"z")
    return (a[2] == b[2] and len(a[1]) == len(b[1])
            and sum(x != y for x,y in zip(a[1], b[1])) == 1
            and all(x == y or (x.isdigit() and y.isdigit()) for x,y in zip(a[1], b[1])))


def _supported_measurement(original, candidate, confirmation):
    """Require two views of the same label and value. Never infer a unit prefix."""
    near, full = _FIELD.fullmatch(candidate), _FIELD.fullmatch(confirmation)
    return bool(near and full and near[1].casefold() == full[1].casefold()
                and near[2] == full[2] and _plausible_change(original, candidate))


def _verify_identifiers(reader, frame, first, indices, selected):
    """Compare only the weak ID rows. Never transfer changes to adjacent quantities."""
    from .paddle_retry import restore_view
    from .router import _usable
    from difflib import SequenceMatcher
    from .windows_preview import _known
    if frame.shape[0]*frame.shape[1] > 65536 or max(frame.shape[:2]) > 1024:
        return None
    candidates = {}
    for profile in ("screen", "desktop"):
        try:
            view = restore_view(frame, profile)
        except FileNotFoundError:
            return None
        result = reader.read(view, mode="direct")
        lines = result.raw.splitlines()
        if not _usable(result) or len(lines) != len(selected):
            return None
        for i in indices:
            source = first.lines[i].text
            if profile == "screen":
                if source != lines[i]:
                    candidates[i] = lines[i]
                continue
            observed = _FIELD.fullmatch(candidates.get(i, ""))
            prior, new = _FIELD.fullmatch(source), _FIELD.fullmatch(lines[i])
            if not observed or not new or observed.groups() != new.groups():
                continue
            if not prior or not _ID.search(new[1]):
                continue
            x, y = prior[2], new[2]
            if not re.fullmatch(r"[A-Z]{1,10}-\d{2,16}", y):
                continue
            if prior[1] != new[1]:
                if (x == y and not all(map(_known, prior[1].split()))
                        and all(map(_known, new[1].split()))
                        and SequenceMatcher(None, prior[1], new[1]).ratio() >= .6):
                    selected[i] = lines[i]
            elif x.upper() == y:
                selected[i] = lines[i]
            elif (len(x) == len(y) and sum(a != b for a,b in zip(x,y)) == 1
                  and re.fullmatch(r"[A-Z]*[^\w\s-][A-Z]*-\d+", x)):
                selected[i] = lines[i]
            else:
                selected[i] = reconcile(source, [lines[i], observed[0]])
        if not candidates:
            break
    return bool(candidates)


def _focus(reader, frame, first, tiny):
    """Return a cheap decision on well-formed, boxed records, else use the page policy."""
    from .paddle_retry import crop, recognize
    from .router import _usable

    if not first.lines or first.raw != "\n".join(c.text for c in first.lines):
        return None
    lines = first.raw.splitlines()
    requests = []
    has_measure = False
    ids = []
    for i, line in enumerate(lines):
        field = _FIELD.fullmatch(line)
        if not field:
            if _PLAIN_QUANTITY.fullmatch(line):
                requests.append((i, "separator"))
                has_measure = True
            elif any(c.isdigit() for c in line) or line.endswith((":", "：")):
                return None
            continue
        key, value = field.groups()
        score = first.lines[i].score
        if score is None:
            return None
        if _ID.search(key) or (tiny and score < .95 and _CODE.fullmatch(value)):
            if _LOWER_CODE.fullmatch(value) and tiny:
                requests.append((i, "case"))
            elif tiny and re.fullmatch(r"(?:[A-Za-z]{1,10}|[A-Z]*[^\w\s-][A-Z]*)-\d{2,16}", value) and score < .98:
                ids.append(i)
            elif not re.fullmatch(r"[A-Z]{1,10}-\d{2,16}", value) or any(c.isdigit() for c in key):
                return None
        elif (m := _MEASURE.fullmatch(value)):
            has_measure = True
            if _FREQUENCY.fullmatch(m[2]):
                requests.append((i, "frequency"))
            elif tiny and score < .96:
                requests.append((i, "number" if m[1][0] in "+−-" else "unsigned"))
        elif re.search(r"[A-Z][A-Z0-9]+[-:]\d|\d[.,]\d", value):
            return None
    if not has_measure or len(requests) > 2 or len(ids) > 2:
        return None
    selected = list(map(_space_label, lines))
    padded = None
    conflict = _verify_identifiers(reader, frame, first, ids, selected) if ids else False
    if conflict is None:
        return None
    for i, why in requests:
        original = lines[i]
        def read_line(tight, sharpen=False, variant=None):
            pixels = crop(frame, first.lines[i].box, tight=tight, sharpen=sharpen, variant=variant)
            if pixels is None:
                return None
            item = recognize(reader, pixels)
            return item["rec_text"] if item and item["rec_score"] >= .90 else None
        if why == "frequency":
            # Mixed-height unit glyphs can disappear in a tightly cropped line.
            # Keep the same label, numeric string and SI prefix in both full views.
            zoom = reader.read(_pixels(frame, "zoom"), mode="direct")
            if not _usable(zoom) or len(zoom.raw.splitlines()) != len(lines):
                return _preview(first, first.raw, "check-paddle-views")
            candidate = zoom.raw.splitlines()[i]
        elif why == "unsigned":
            candidate = read_line(False, variant="contrast")
        else:
            candidate = read_line(why == "number")
        if candidate is None:
            return None
        if candidate == original:
            continue
        conflict = True
        if why == "unsigned":
            a, b = _FIELD.fullmatch(original), _FIELD.fullmatch(candidate)
            if b and b[1] == a[1] and b[2] == "-"+a[2]:
                confirm = _FIELD.fullmatch(read_line(False, variant="wide") or "")
                if confirm and confirm.groups() == b.groups():
                    selected[i] = confirm[0]
        elif why == "separator":
            gap = _PLAIN_QUANTITY.fullmatch(original)
            other = _FIELD.fullmatch(candidate)
            if (other and gap[1] == other[1] and _MEASURE.fullmatch(other[2])
                    and gap[2].replace(" ","") == other[2].replace(" ","")):
                selected[i] = candidate
        elif why == "case":
            a, b = _FIELD.fullmatch(original), _FIELD.fullmatch(candidate)
            if (b and b[1] == a[1] and b[2] == a[2].upper()
                    and candidate == read_line(True, True)):
                selected[i] = candidate
        else:
            if not _plausible_change(original, candidate):
                continue
            if padded is None:
                alt = reader.read(frame, mode="enlarge")
                if not _usable(alt):
                    raise ValueError("Incomplete measurement confirmation")
                padded = alt.raw.splitlines()
            if len(padded) == len(lines) and _supported_measurement(original, candidate, padded[i]):
                selected[i] = candidate
    text = "\n".join(selected)
    if conflict:
        return _preview(first, text, "check-paddle-views")
    return first if text == first.raw else _preview(first, text, "check-paddle-spacing")


def _vision_sign(reader, frame, first):
    """Require two isolated, matching readings before previewing an ambiguous dash."""
    import cv2
    import numpy as np
    from .layout import ink_bands
    from .router import _usable
    lines = first.raw.splitlines()
    indices = [i for i,line in enumerate(lines) if re.search(r"[:：]\s*~\d",line)]
    if len(indices) != 1:
        return None
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    if np.median(gray) < 128:
        gray = 255-gray
    h, w = gray.shape
    bands = ink_bands(gray.tobytes(), w, h)
    i = indices[0]
    flag = "check-paddle-views"
    if len(bands) != len(lines):
        return _preview(first, first.raw, flag)
    x,y,r,b = bands[i]
    if r-x > 640 or not 3 <= b-y <= 16:
        return _preview(first, first.raw, flag)
    # The expected string is only a constraint. Output must come from both calls.
    expected = lines[i].replace("~", "-", 1)
    for scale in (4, 6):
        ink = cv2.resize(gray[y:b,x:r], None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        ink = cv2.copyMakeBorder(ink,16,16,16,16,cv2.BORDER_CONSTANT,value=255)
        result = reader.read(cv2.cvtColor(ink,cv2.COLOR_GRAY2BGR), mode="direct")
        if not _usable(result) or result.raw.strip() != expected:
            return _preview(first, first.raw, flag)
    lines[i] = result.raw.strip()
    return _preview(first, "\n".join(lines), flag)


def _vision_digits(reader, frame, first, height):
    """Resolve a single ambiguous digit, without modifying letters, units or separators."""
    from .paddle_retry import restore_view
    from .router import _usable
    h, w = frame.shape[:2]
    if height > 6 or h*w > 65536 or max(h,w) > 1024:
        return None
    lines = first.raw.splitlines()
    ids = []
    for i, line in enumerate(lines):
        m = _FIELD.fullmatch(line)
        if not m:
            continue
        key, value = m.groups()
        if _ID.search(key):
            if not re.fullmatch(r"[A-Z]{1,10}-\d{2,16}", value):
                return None
            if "8" in value:
                ids.append(i)
        elif height < 6 and _MEASURE.fullmatch(value) and "1" in value:
            ids.append(i)
    if not ids:
        return None
    # Lost counters and stems in tiny print often make 0 look like 8, or 4 like 1.
    candidates = {}
    for profile in ("screen", "desktop"):
        try:
            view = restore_view(frame, profile)
        except FileNotFoundError:
            return None
        result = reader.read(view, mode="direct")
        other = result.raw.splitlines()
        if not _usable(result) or len(other) != len(lines):
            return _preview(first, first.raw, "check-paddle-views")
        if profile == "screen":
            for i in ids:
                if len(lines[i]) != len(other[i]):
                    continue
                a, b = _FIELD.fullmatch(lines[i]), _FIELD.fullmatch(other[i])
                if not b or a[1] != b[1]:
                    continue
                diff = [(a,b) for a,b in zip(lines[i],other[i]) if a != b]
                if diff in ([("8","0")], [("1","4")]):
                    candidates[i] = other[i]
            if not candidates:
                return first if other == lines else _preview(first, first.raw, "check-paddle-views")
        else:
            for i, text in candidates.items():
                if text == other[i]:
                    lines[i] = text
    return _preview(first, "\n".join(lines), "check-paddle-views")


def review_crop(reader, frame, height, *, vision, evidence=None):
    """Return None for ordinary routing. Keep direct boxes, raw text and plan together."""
    direct = []
    result = _review_crop(reader, frame, height, vision=vision, evidence=direct)
    if evidence is not None and not vision:
        evidence.extend(direct)
    h, w = frame.shape[:2]
    if (vision or not result or not height or height > 9.5 or h*w > 65536
            or min(w, h) < 8 or max(w, h) > 1024 or "paddle-retry-failed" in result.warnings):
        return result
    try:
        from .panel_profiles import review_fields
        result = review_fields(frame, result)
    except (OSError, ValueError, ImportError, KeyError):
        pass
    result = fit_preview(frame, result, height)
    return preserve_direct(reader, frame, height, direct, result)


def preserve_direct(reader, frame, height, direct, result, *, enlarged=False):
    h, w = frame.shape[:2]
    if not direct or not height or height > 9.5 or h*w > 65536 or min(h, w) < 8 or max(h, w) > 1024:
        return result
    from zipfile import BadZipFile
    try:
        from .paddle_guard import protect
        return protect(reader, frame, direct[0], result, enlarged=enlarged)
    except (ImportError, OSError, ValueError, KeyError, BadZipFile):
        return result


def fit_preview(frame, result, height):
    """Use only a small single-engine reading. Never discard an earlier warning."""
    from zipfile import BadZipFile
    h, w = frame.shape[:2]
    if (not result or not height or height > 9.5 or h*w > 65536 or min(w, h) < 8
            or max(w, h) > 1024 or "paddle-retry-failed" in result.warnings):
        return result
    try:
        from .panel_fit import check
        return check(frame, result)
    except (OSError, ValueError, ImportError, KeyError, BadZipFile):
        return result


def _targets_agree(lines, second):
    """A different note does not require a third pass over two intact fields."""
    if not 3 <= len(lines) <= 6 or len(lines) != len(second):
        return False
    ids = values = 0
    for line, other in zip(lines, second):
        item = _FIELD.fullmatch(line)
        if item and _ID.search(item[1]):
            if line != other or not re.fullmatch(r"[A-Z0-9]{1,4}-\d{2,9}", item[2]):
                return False
            ids += 1
        elif item and _MEASURE.fullmatch(item[2]):
            if line != other:
                return False
            values += 1
        elif line != other and (re.findall(r"\d+", line) != re.findall(r"\d+", other)
                                or any(c in line+other for c in "+-.,%")):
            return False
    return ids == values == 1


def _review_crop(reader, frame, height, *, vision, evidence=None):
    import cv2
    from .router import _usable
    h, w = frame.shape[:2]
    if w*h > 1_000_000 or (vision and (not height or (height > 20 and h > 180))):
        return None
    first = reader.read(frame, mode="direct")
    if not _usable(first):
        return None
    if evidence is not None:
        evidence.append(first)
    if not vision and first.lines:
        grid = ordered_grid(first.lines)
        if grid:
            return _preview(first, grid, "check-table-order")
    if not height:
        return None
    tiny = height <= 9.5
    if not _record(first.raw):
        if tiny and not vision and first.lines and w*h <= 65536:
            from .panel import review_panel, unmarked_pair
            if unmarked_pair(first.lines):
                try:
                    return review_panel(reader, frame, first)
                except (RuntimeError, ValueError, OSError, KeyError, TypeError, cv2.error):
                    return _preview(first, first.raw, "paddle-retry-failed")
        return None
    if vision and not tiny:
        return first
    size = 3 if tiny else 2
    if size*max(h, w) > 4096 or size*size*h*w > _LIMIT:
        return first

    def retry(variant):
        result = reader.read(_pixels(frame, variant), mode="direct")
        if not _usable(result):
            raise ValueError("Incomplete reread")
        return result.raw

    try:
        if vision:
            sign = _vision_sign(reader, frame, first)
            if sign is not None:
                return sign
            digits = _vision_digits(reader, frame, first, height)
            if digits is not None:
                return digits
            # Well-formed multirow panels need no second generation unless
            # very small or missing a separator. Digit checks ran above.
            compact = len(first.raw.splitlines()) >= 3 and height >= 6
            if ((height > 7 or compact)
                    and not re.search(r"[:：]\s*[A-Z]{1,10} \d{2,16}\b", first.raw)):
                return first
        else:
            if tiny:
                from .panel import review_panel
                panel = review_panel(reader, frame, first)
                if panel is not None:
                    return panel
            focused = _focus(reader, frame, first, tiny)
            if focused is not None:
                return focused
        second = retry("contrast" if vision else "zoom")
        if second == first.raw:
            text = "\n".join(map(_space_label, second.splitlines())) if not vision else second
            return first if text == second else _preview(first, text, "check-paddle-spacing")
        # A split label/value can be rejoined only when the text is unchanged.
        if not vision and _joined(first, second):
            return _preview(first, second, "check-paddle-views")
        lines = first.raw.splitlines()
        if len(lines) != len(second.splitlines()):
            return _preview(first, first.raw, "check-paddle-views")
        views = [second.splitlines()]
        if tiny and (vision or not _targets_agree(lines, views[0])):
            broken = any(m and _ID.search(m[1]) and not re.fullmatch(r"[A-Z]+-\d+", m[2])
                         for m in map(_FIELD.fullmatch, lines))
            third = retry("narrow" if vision or not broken else "sharp")
            if len(lines) == len(third.splitlines()):
                views.append(third.splitlines())
        selected = [reconcile(line, [v[i] for v in views]) for i,line in enumerate(lines)]
        if vision:
            # Generative readers have no character confidences. Correlated
            # contrast retries can agree on the same wrong ID. Require an
            # independent view without changing polarity or aspect ratio.
            changed = [i for i,(a,b) in enumerate(zip(lines, selected))
                       if a != b and re.sub(r"\W","",a) != re.sub(r"\W","",b)]
            if changed:
                confirm = retry("plain").splitlines()
                for i in changed:
                    if len(confirm) != len(lines) or confirm[i] != selected[i]:
                        selected[i] = lines[i]
        text = "\n".join(selected if vision else map(_space_label, selected))
        return _preview(first, text, "check-paddle-views")
    except (RuntimeError, ValueError, OSError, KeyError, TypeError, cv2.error):
        return _preview(first, first.raw, "paddle-retry-failed")
