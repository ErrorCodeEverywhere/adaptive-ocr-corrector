"""Review small, labelled horizontal records using the selected Paddle line model."""

from difflib import SequenceMatcher
import re

from .paddle_review import _FIELD, _ID, _MEASURE, _FREQUENCY, _preview, _space_label
from .paddle_retry import recognize
from .windows_preview import _known


# Restrict proposals to single, labelled quantities. Do not reinterpret
# exponents, ranges, thousands separators, dates, codes or free text as decimals.
_NUMBER = re.compile(r"([+−-]?)\s*(\d{1,9}(?:[.,]\d{1,6})?)\s*([a-zA-Zµμ°%Ω/²³]{1,10})")
_CODE = re.compile(r"[A-Z]{1,10}-\d{2,12}")
_FUSED = re.compile(r"[A-Za-z]{1,24}[a-z][A-Z]{1,10}-\d{2,12}")
_CODE_LIKE = re.compile(r"[A-Za-z\[\]]{1,10}[- :·]\d{1,11}[A-Za-z0-9]")
_UNMARKED = re.compile(r"([A-Za-z][A-Za-z ]{1,32}?)(?:\s+|(?=[+−-]))"
                       r"((?:[+−-]?\d+[.,]\d+|[+−-]\d{4,8})\s*[A-Za-zµμΩ°%/²³]{1,10}"
                       r"|[A-Za-z]{1,10}-\d{2,12})")
_QUANTITY_LIKE = re.compile(r"[+−:.\d•-][+−:.,\d A-Za-zµμ°Ω%/²³#-]{1,40}")
_UNITS = frozenset(("m mm cm nm µm km Hz kHz MHz GHz s ms µs kg mg g V mV nV kV A mA nA µA W mW "
                    "kW MW N kN Pa kPa MPa bar dB °C °F K % Ω m/s").split())


def _key_known(text):
    return all(_known(s) for s in text.split())


def _label(text):
    # Preserve ordinary words and identifiers. Separate a fused uppercase ID
    # only at a word boundary supported by the local vocabulary.
    m = re.fullmatch(r"([A-Za-z]{3,24}[a-z])ID", text)
    if m and _known(m[1]) and not _known(text):
        return m[1]+" ID"
    # Only a key can be a word. Never run lexical substitution on a code
    # or quantity. Restrict it to the common lower-case ell / digit confusion.
    # A numbered key ending in an ell (e.g. Level1) is not a double ell.
    if (re.fullmatch(r"[A-Za-z]{3,}1", text) and text[-2].lower() != "l"
            and _known(text[:-1]+"l")):
        return text[:-1]+"l"
    return text


def _compact(text):
    return "".join(text.split())


def _one_change(a, b):
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    if len(a) > len(b):
        a, b = b, a
    return len(a)+1 == len(b) and any(a == b[:i]+b[i+1:] for i in range(len(b)))


def _missing_key(short, full):
    """Check whether a longer, observed key explains a damaged ID label."""
    before, after = (_compact(s).casefold() for s in (short, full))
    if (not _ID.search(full) or not _key_known(full) or len(before) < 3
            or not 0 < len(after)-len(before) <= 5 or before[:2] != after[:2]):
        return False
    # Do not reinterpret an existing role (e.g. Serial as Serial ID), or
    # turn one well-formed key into another via an arbitrary substitution.
    if _ID.fullmatch(short) or full.casefold().startswith(short.casefold()+" "):
        return False
    rest = iter(after)
    return all(ch in rest for ch in before)


def _proposed_key(source, candidate):
    """A crop may restore a key without making any claim about the value."""
    a = _FIELD.fullmatch(source) or _UNMARKED.fullmatch(source)
    b = _FIELD.fullmatch(candidate)
    if not (a and b and _CODE.fullmatch(a[2]) and a[2] == b[2]):
        return None
    if (_missing_key(a[1], b[1]) or
            (source.startswith(a[1]+" :") and not _ID.search(a[1])
             and b[1] == a[1]+" ID" and _key_known(b[1]))):
        return b[1]
    return None


def _split_observed(source, stream):
    """Recover a fused row only when the model shows the actual split twice."""
    seen = set()
    for row in stream:
        if not row or row["rec_score"] < .94:
            continue
        match = _FIELD.fullmatch(row["rec_text"])
        if not match:
            continue
        key, value = match.groups()
        if not (_ID.search(key) and _key_known(key) and _CODE.fullmatch(value)
                and source.endswith(value)):
            continue
        fragment = source[:-len(value)]
        if not (_missing_key(fragment, key) or _compact(key) == fragment
                or (len(fragment) >= 2 and fragment.islower()
                    and _compact(key).casefold().startswith(fragment, 1))):
            continue
        if (key, value) in seen:
            return key + ": " + value
        seen.add((key, value))
    return None


def _needs_confirmation(source, primary, alternate):
    """Spend the last row retry only if it can resolve a disputed ID."""
    if any(_proposed_key(source, r["rec_text"]) for r in (primary, alternate)):
        return True
    old = _FIELD.fullmatch(source)
    b = _FIELD.fullmatch(alternate["rec_text"])
    if not old or not b or b[1] != old[1]:
        return False
    if not _CODE.fullmatch(old[2]) or not _CODE.fullmatch(b[2]):
        return False
    return (old[2] != b[2] and _one_change(old[2], b[2])
            and _compact(primary["rec_text"]).endswith(b[2]))


def _prefix_support(source, proposal, score, support, peak):
    """Keep a complete digit sequence when recovering a dropped prefix letter."""
    old, tail = source.split("-")
    new, other = proposal.split("-")
    if tail != other or not _one_change(old, new):
        return False
    if len(new) == len(old)+1:
        return score < .98 and support >= .95 and peak >= .98
    return support >= .96 and support >= score+.02 and peak >= .98


def _duplicate_unit(pixels, box):
    """Check for two separate or touching similar-width glyphs on the right."""
    import numpy as np
    l,t,r,b = (2*v for v in box)
    ink = pixels[t:b,l:r,0] < 155
    ys,xs = np.where(ink)
    if not ys.size:
        return False
    height = int(ys.max()-ys.min()+1)
    cols = np.unique(xs)
    gaps = np.flatnonzero(np.diff(cols) > max(3, .34*height))
    if not gaps.size:
        return False
    cut = int(cols[gaps[-1]+1])
    glyphs = ink[:,cut:int(cols[-1])+1]
    width = glyphs.shape[1]
    if not 1.4*height <= width <= 2.6*height:
        return False
    # One wide m normally has three stems. Require more than three and
    # allow one pixel of raster quantization between the repeated glyphs.
    stems = glyphs.sum(axis=0) >= .48*height
    if np.count_nonzero(np.diff(np.r_[False, stems, False])) < 8:
        return False
    for period in range(width//2-1, width//2+2):
        if period < 3:
            continue
        n = min(period, width-period)
        a, b = glyphs[:,:n], glyphs[:,period:period+n]
        if np.count_nonzero(a & b) >= .70*max(a.sum(),b.sum(),1):
            return True
    return False


def _quantity_change(value, proposal, score, support):
    """Admit only a small, corroborated change, not a numeric format conversion."""
    new = _NUMBER.fullmatch(proposal)
    if not new or new[3] not in _UNITS or not _QUANTITY_LIKE.fullmatch(value):
        return False
    a, b = _compact(value), _compact(proposal)
    if a == b:
        return True
    old = _NUMBER.fullmatch(value)
    if not old:
        if value.startswith("•"):
            return ((score < .95 and support >= .95 or score < .97 and support >= .98)
                    and new[1] == "+"
                    and a[1:] == b[1:] and "." in new[2])
        if value.endswith("#") and len(new[3]) > 1:
            return (score < .97 and support >= .97 and "." in new[2]
                    and a[:-1] == new[1]+new[2])
        if re.search(r"\d[-−+/]\d|\d[eE][+−-]?\d", a) or a.count(".")+a.count(",") > 1:
            return False
        if a.startswith(("+","-","−")) and a[0] != b[0]:
            return False
        return score < .98 and _one_change(a, b)
    sign, digits, unit = old.groups()
    # Never reverse or drop a sign, or change the case of a recognized SI unit.
    if sign and sign != new[1]:
        return False
    if unit != new[3]:
        if (unit not in _UNITS and new[3].endswith("Hz") and sign == new[1]
                and digits == new[2] and len(unit) == len(new[3])+1
                and unit[0] == new[3][0] and unit[-1] == new[3][-1]
                and score < .97 and support >= .96):
            return True
        if (sign == new[1] and digits == new[2] and score < .95 and support >= .96
                and unit.startswith("nl") and new[3] == "m"+unit[2:] and len(unit) > 2):
            return True
        if (sign != new[1] or digits.replace(",", ".") != new[2].replace(",", ".")
                or not _one_change(unit, new[3])):
            return False
        if unit not in _UNITS:
            return score < .98 or (support >= .97 and len(unit) == len(new[3])+1
                                   and len(new[3]) >= 2 and unit[0] == new[3][0])
        return (score < .96 and support >= .95 and unit[1:] == new[3][1:]
                and {unit[0], new[3][0]} == {"m", "n"})
    if sign != new[1]:
        return score < .97 and (digits == new[2] or
                                (new[1] == "+" and digits == "1"+new[2]))
    if digits == new[2]:
        return True
    if re.fullmatch(r"\d+,\d{1,2}", digits) and digits.replace(",", ".") == new[2]:
        return score < .97 and support >= .98
    if "." in digits or "," in digits:
        return (score < .97 and _one_change(digits, new[2])
                and re.sub(r"\d", "d", digits) == re.sub(r"\d", "d", new[2]))
    return (score < .98 and "." in new[2] and len(new[2].split(".")[1]) != 3
            and new[2].replace(".", "") == digits)


def _choice(source, score, readings, is_id, *, repeated=False):
    """Keep the best-supported label separate from its undivided observed value."""
    original = _FIELD.fullmatch(source) or _UNMARKED.fullmatch(source)
    a, b = (_FIELD.fullmatch(item["rec_text"]) or _UNMARKED.fullmatch(item["rec_text"])
            for item in readings)
    if not original or not a or not b:
        return source
    label, value = original.groups()
    support = min(item["rec_score"] for item in readings)
    if (is_id and a.groups() == b.groups() and _FIELD.fullmatch(b[0])
            and (support >= .94 or (support >= .91 and _UNMARKED.fullmatch(source)
                                    and max(r["rec_score"] for r in readings) >= .96))):
        restored = _proposed_key(source, a[0])
        if restored:
            return restored + ": " + value
    if any(SequenceMatcher(None, label.lower(), key.lower()).ratio() < .60
           for key in (a[1], b[1])):
        return source
    if _compact(a[2]) != _compact(b[2]):
        if not is_id or a[2].upper() != b[2].upper():
            return source
        if _CODE.fullmatch(value) and a[2].upper() == value:
            proposed = value
        elif _CODE.fullmatch(a[2]) and not _CODE.fullmatch(value):
            proposed = a[2]
        else:
            return source
    else:
        proposed = a[2]
    if support < .90:
        return source
    if is_id:
        code = _compact(proposed)
        if not _CODE.fullmatch(code):
            return source
        if re.fullmatch(r"\d+-\d+", value):
            return source
        if _CODE.fullmatch(value) and value.split("-")[0] != code.split("-")[0]:
            if not _prefix_support(value, code, score, support, max(r["rec_score"] for r in readings)):
                return source
        raw = value.upper().replace(" ", "-")
        if not _one_change(raw, code):
            # A non-digit ending is occasionally read as a letter. Require
            # a stable prefix and strong agreement on the complete code.
            if not (support >= .98 and len(raw) == len(code) and
                    raw[:-2] == code[:-2] and raw[-1].isalpha()):
                return source
        if _CODE.fullmatch(value) and score >= .98 and value != code:
            if support < .99 or not all(x == y or (x,y) in (("1","4"),("8","0"))
                                       for x,y in zip(value, code)):
                return source
        proposed = code
    else:
        old, new = _NUMBER.fullmatch(value), _NUMBER.fullmatch(proposed)
        duplicate = (repeated and support >= .96 and old and new
                     and old.groups()[:2] == new.groups()[:2] and old[3] == "m" and new[3] == "mm")
        if not duplicate and not _quantity_change(value, proposed, score, support):
            return source
        sign, number, unit = _NUMBER.fullmatch(proposed).groups()
        proposed = sign + number + " " + unit
    if _label(label) != label:
        label = _label(label)
    elif not _key_known(label) or not _FIELD.fullmatch(source):
        known = {s for s in (a[1],b[1]) if _key_known(s)}
        if len(known) == 1 and (a[1] == b[1] or proposed == value):
            label = next(iter(known))
    if label == original[1] and proposed == value and (":" in source or
            not all(":" in r["rec_text"] for r in readings)):
        return source
    return label + ": " + proposed


def _targets(lines):
    ids, amounts = [], []
    for i, line in enumerate(lines):
        item = _FIELD.fullmatch(line.text) or _UNMARKED.fullmatch(line.text)
        if not item:
            if _FUSED.fullmatch(line.text):
                ids.append(i)
                continue
            # An unlabelled integer at the end of an auxiliary note is
            # not a second measurement. Never edit this line.
            note = re.fullmatch(r"([A-Za-z][A-Za-z ,]{1,36}) +[0-9]{1,6}", line.text)
            if ids and amounts and note:
                if _key_known(note[1].replace(",", " ")):
                    continue
                # A damaged counter is safe to leave alone only when one
                # of the target fields is already visibly malformed.
                pair = [_FIELD.fullmatch(lines[j].text) for j in (ids[0], amounts[0])]
                if (all(pair) and (" " in pair[0][2] or re.match(r"[+−-] +\d", pair[1][2])
                                   or (_key_known(pair[1][1]) and re.fullmatch(r"[+−-]\d{4,8} [a-zA-Z]+", pair[1][2]))
                                   or not _key_known(pair[1][1]))):
                    continue
                # A weak trailing counter alone need not trigger two page
                # retries if both target fields are strong and well formed.
                if (all(pair) and _ID.search(pair[0][1]) and _CODE.fullmatch(pair[0][2])
                        and _MEASURE.fullmatch(pair[1][2]) and _key_known(pair[0][1])
                        and (getattr(lines[ids[0]], "score", None) or 0) >= .99
                        and (getattr(lines[amounts[0]], "score", None) or 0) >= .96):
                    continue
            if any(c.isdigit() for c in line.text) or line.text.endswith((":", "：")):
                return None
            continue
        key, value = item.groups()
        recognizable_code = _CODE_LIKE.fullmatch(value) and (_ID.search(key) or "-" in value)
        mixed_code = _ID.search(key) and re.fullmatch(r"[A-Za-z0-9]{1,6}-\d{2,12}", value)
        if recognizable_code or mixed_code:
            ids.append(i)
        elif (_QUANTITY_LIKE.fullmatch(value) and any(c.isdigit() for c in value)
              and not value.isdecimal()):
            amounts.append(i)
    if len(ids) != 1 or len(amounts) != 1:
        return None
    return ids[0], amounts[0]


def _ambiguous_code(key, value, readings):
    if not _CODE.fullmatch(value) or not _key_known(key):
        return True
    for row in readings:
        m = _FIELD.fullmatch(row["rec_text"])
        if row["rec_score"] < .90 or (m and m[2] != value):
            return True
    return False


def _restore(frame):
    import cv2
    import numpy as np
    from .stroke_filter import restore
    image = frame.astype(np.float32)
    bg = np.median(image, axis=(0,1))
    if bg.mean() < 128:
        image, bg = 255-image, 255-bg
    ink = np.maximum(0, bg-image)
    # The filter is trained on subpixel antialiasing, not gray scans.
    if np.count_nonzero(np.ptp(ink, axis=2) > 40) < .012*ink.shape[0]*ink.shape[1]:
        return None
    pixels = restore(*cv2.split(255-ink), profile="panel")
    return cv2.cvtColor(pixels, cv2.COLOR_GRAY2BGR)


def _tight_row(row):
    import cv2
    import numpy as np
    x,y,w,h = cv2.boundingRect((row[:,:,0]<165).astype(np.uint8))
    if not w or h < 4:
        return None
    border = max(1, round(.19*h))
    return cv2.copyMakeBorder(row[y:y+h,x:x+w].copy(), border,border,5,5,
                              cv2.BORDER_CONSTANT, value=(255,255,255))


def _read_row(reader, pixels, box):
    import cv2
    l,t,r,b = (2*v for v in box)
    row = pixels[t:b,l:r]
    if row.shape[0] < 6 or row.shape[1] < 12:
        return
    yield recognize(reader, row.copy())
    tight = _tight_row(row)
    if tight is None:
        return
    yield recognize(reader, tight)
    if tight.shape[1] <= 3200:
        wide = cv2.resize(tight, None, fx=1.25, fy=1, interpolation=cv2.INTER_CUBIC)
        yield recognize(reader, wide)
        if tight.shape[1] <= 2600:
            yield recognize(reader, cv2.resize(tight, None, fx=1.5, fy=1, interpolation=cv2.INTER_CUBIC))


def _isolated_reads(reader, pixels, box, *, quantity=False):
    """Read the contiguous value beyond a visible gap, without the label."""
    import cv2
    import numpy as np
    l,t,r,b = (2*v for v in box)
    tight = _tight_row(pixels[t:b,l:r])
    if tight is None:
        return
    cols = np.flatnonzero((tight[:,:,0] < 165).any(axis=0))
    gap, start = max(((int(y-x-1), int(y)) for x,y in zip(cols, cols[1:])
                      if not quantity or y < .60*tight.shape[1]), default=(0,0))
    if gap < max(3, .20*tight.shape[0]) or not .28 < start/tight.shape[1] < .78:
        return
    tail = tight[:,start-min(gap,4):].copy()
    for scale in ((1.0, 1.25) if quantity else (1.5, 1.0, 1.75)):
        view = tail if scale == 1 else cv2.resize(tail, None, fx=scale, fy=1, interpolation=cv2.INTER_CUBIC)
        yield recognize(reader, view)


def _check_suffix(source, score, reads, isolated):
    """Confirm a specific ambiguity. Never synthesize a code from two outputs."""
    if not _CODE.fullmatch(source) or score >= .995:
        return None
    prefix, digits = source.split("-")
    first = next(isolated, None)
    if not first or first["rec_score"] < .98:
        return None
    candidate = first["rec_text"]
    if candidate == source or not _CODE.fullmatch(candidate):
        return None
    letters, tail = candidate.split("-")
    if len(prefix) == 1 and letters == prefix*2 and tail == digits:
        if score >= .98:
            return None
        for item in isolated:
            if item and item["rec_text"] == candidate and item["rec_score"] >= .95:
                return candidate
        return None
    if letters != prefix or len(digits) != len(tail):
        return None
    diff = [(x,y) for x,y in zip(digits, tail) if x != y]
    if len(diff) != 1 and not (diff == [("8","0")]*2 and score < .94):
        return None
    if len(reads) < 2:
        return None
    exact = False
    for read in reads:
        match = _FIELD.fullmatch(read["rec_text"])
        if not match or match[2].upper() != candidate or read["rec_score"] < (.985 if score >= .98 else .94):
            return None
        exact |= match[2] == candidate
    return candidate if exact else None


def _signed_decimal(number, isolated, rows):
    """Require a whole-row reading and two tight crops to agree on the point."""
    sign, digits, unit = number.groups()
    if not sign or not re.fullmatch(r"\d{4,8}", digits) or unit not in _UNITS:
        return None
    first, second = next(isolated, None), next(isolated, None)
    if not first or not second or min(first["rec_score"], second["rec_score"]) < .98:
        return None
    value = first["rec_text"]
    match = _NUMBER.fullmatch(value)
    if (not match or second["rec_text"] != value or match[1] != sign or match[3] != unit
            or not re.fullmatch(r"\d+\.\d\d", match[2]) or match[2].replace(".", "") != digits):
        return None
    for row in rows:
        if row and row["rec_score"] >= .95:
            field = _FIELD.fullmatch(row["rec_text"])
            if field and field[2] == value:
                return sign+match[2]+" "+unit
    return None


def _recover_role(key, value, rows):
    """Two complete keys can establish a missing role without changing an ID."""
    matches = [_FIELD.fullmatch(r["rec_text"]) for r in rows if r and r["rec_score"] >= .96]
    if len(matches) != 2 or not all(matches) or matches[0][1] != matches[1][1]:
        return None
    label = matches[0][1]
    if not _missing_key(key, label) or not _CODE.fullmatch(value):
        return None
    # Only the label is in scope. Never convert an original zero to O.
    prefix, digits = value.split("-")
    if all(m[2].partition("-")[0].replace("0","O") == prefix
           and m[2].partition("-")[2] == digits for m in matches):
        return label+": "+value
    return None


def unmarked_pair(lines):
    """Require both field shapes and a known measurement key on delimiter-free cards."""
    if not 2 <= len(lines) <= 6 or any(len(row.text) > 96 or "\t" in row.text for row in lines):
        return False
    targets = _targets(lines)
    if not targets:
        return False
    code, reading = (_UNMARKED.fullmatch(lines[i].text) for i in targets)
    number = reading and _NUMBER.fullmatch(reading[2])
    return bool(code and number and _CODE.fullmatch(code[2]) and _key_known(reading[1])
                and number[3] in _UNITS)


def _lost_strokes(value, first, second, isolated):
    """Require three observed digit strings before accepting a lost counter."""
    prefix, digits = value.split("-")
    if "8" not in digits or min(first["rec_score"], second["rec_score"]) < .94:
        return None
    pair = [_FIELD.fullmatch(r["rec_text"]) for r in (first, second)]
    if not all(pair):
        return None
    codes = [re.fullmatch(r"([A-Z0-9]{1,2})-(\d+)", item[2]) for item in pair]
    if not all(codes) or codes[0][2] != codes[1][2]:
        return None
    new_digits = codes[0][2]
    if (len(digits) != len(new_digits) or
            [(x,y) for x,y in zip(digits,new_digits) if x != y] != [("8","0")]):
        return None
    proposal = prefix+"-"+new_digits
    for row in isolated:
        if row and row["rec_text"] == proposal and row["rec_score"] >= .97:
            return proposal
    return None


def review_panel(reader, frame, first):
    """Skip repeated page detection. Unsupported readers retain normal review."""
    h,w = frame.shape[:2]
    if w*h > 65536 or max(w,h)>1024 or not first.lines:
        return None
    lines = first.raw.splitlines()
    if lines != [v.text for v in first.lines]:
        return None
    targets = _targets(first.lines)
    if not targets:
        return None
    selected = list(map(_space_label, lines))
    pixels = None
    conflict = False
    for i in targets:
        is_id = i == targets[0]
        line = first.lines[i]
        if is_id and _FUSED.fullmatch(line.text):
            pixels = _restore(frame)
            if pixels is None:
                return None
            split = _split_observed(line.text, _read_row(reader, pixels, line.box))
            if not split:
                return None
            selected[i] = split
            conflict = True
            continue
        key, value = (_FIELD.fullmatch(line.text) or _UNMARKED.fullmatch(line.text)).groups()
        if _label(key) != key:
            selected[i] = _label(key)+line.text[len(key):]
        if line.score is None:
            return None
        number = _NUMBER.fullmatch(value)
        short_id = is_id and bool(re.fullmatch(r"[A-Z]-\d{2,12}", value))
        if (is_id and _ID.search(key) and _CODE.fullmatch(value) and line.score >= .99
                and "1" not in value and ": " in line.text and _key_known(key)):
            other = _FIELD.fullmatch(lines[targets[1]])
            amount = other and _NUMBER.fullmatch(other[2])
            if line.score >= .995 or (amount and amount[3] in _UNITS):
                continue
        if not is_id and number:
            sign, digits, unit = number.groups()
            if _FREQUENCY.fullmatch(unit):
                return None
            if (line.score >= .97 and _MEASURE.fullmatch(value) and "." in digits
                    and unit in _UNITS and _key_known(key) and ":" in line.text):
                continue
            if ":" in line.text and value != sign+digits+" "+unit:
                selected[i] = key+": "+sign+digits+" "+unit
        if pixels is None:
            try:
                pixels = _restore(frame)
            except FileNotFoundError:
                return None
            if pixels is None:
                return None
        stream = _read_row(reader, pixels, line.box)
        primary = next(stream, None)
        if not primary:
            return None
        if short_id and line.score < .98 and _ID.search(key) and _key_known(key):
            doubled = _check_suffix(value, line.score, (), _isolated_reads(reader, pixels, line.box))
            if doubled:
                selected[i] = key+": "+doubled
                conflict = True
                continue
        if (primary["rec_text"] == line.text and selected[i] == line.text and _key_known(key)
                and ":" in line.text and (not is_id or (_ID.search(key) and ": " in line.text))):
            if not _FIELD.fullmatch(line.text):
                return None
            continue
        conflict = True
        alternate = next(stream, None)
        if alternate:
            repeated = (not is_id and number and number[3] == "m"
                        and _duplicate_unit(pixels, line.box))
            text = _choice(line.text, line.score, [primary, alternate], is_id, repeated=repeated)
            if (is_id and text == line.text and _CODE.fullmatch(value)
                    and line.score < .98 and _key_known(key)):
                suffix = _lost_strokes(value, primary, alternate,
                                       _isolated_reads(reader, pixels, line.box))
                if suffix:
                    text = key+": "+suffix
            if (is_id and text == line.text and short_id and not _key_known(key)
                    and line.score < .94):
                restored = _FIELD.fullmatch(alternate["rec_text"])
                if (restored and _key_known(restored[1]) and _ID.search(restored[1])
                        and _one_change(key, restored[1]) and _CODE.fullmatch(restored[2])
                        and restored[2].split("-")[1] == value.split("-")[1]):
                    wide = next(stream, None)
                    if (wide and wide["rec_text"] == alternate["rec_text"]
                            and min(wide["rec_score"], alternate["rec_score"]) >= .98):
                        text = restored[1]+": "+value
            if is_id and text == line.text and _CODE.fullmatch(value) and not short_id:
                pair = [_FIELD.fullmatch(r["rec_text"]) for r in (primary, alternate)]
                if (all(pair) and pair[0][2].upper() == pair[1][2].upper() != value
                        and _CODE.fullmatch(pair[0][2].upper())):
                    verified = _check_suffix(value, line.score, (primary, alternate),
                                             _isolated_reads(reader, pixels, line.box))
                    if verified:
                        if _key_known(key):
                            text = key+": "+verified
                        elif (pair[0][1] == pair[1][1] and _ID.search(pair[0][1])
                              and _key_known(pair[0][1]) and _one_change(key, pair[0][1])):
                            text = pair[0][1]+": "+verified
            if (is_id and text == line.text and _UNMARKED.fullmatch(line.text)
                    and not _ID.search(key) and not _key_known(key)):
                split = _split_observed(_compact(line.text), stream)
                if split:
                    text = split
            if (not is_id and number and number[1] and number[2].isdigit()
                    and _key_known(key) and line.score < .99
                    and (not _FIELD.fullmatch(line.text) or text == line.text)):
                isolated = _isolated_reads(reader, pixels, line.box, quantity=True)
                value_read = _signed_decimal(number, isolated, (primary, alternate, next(stream, None)))
                if value_read:
                    text = key+": "+value_read
                elif not _FIELD.fullmatch(line.text):
                    return None
            check_id = is_id and _needs_confirmation(line.text, primary, alternate)
            missing_role = is_id and _CODE.fullmatch(value) and not _ID.search(key)
            check_id = check_id or missing_role or (is_id and not _FIELD.fullmatch(line.text))
            check_colon = not is_id and ";" in line.text and ":" in alternate["rec_text"]
            check_sign = not is_id and value.startswith("•")
            check_unit = (not is_id and number and number[3] not in _UNITS
                          and alternate["rec_score"] >= .93 and line.score < .98)
            if text == line.text and (check_id or check_colon or check_unit or check_sign or repeated):
                wide = next(stream, None)
                if wide:
                    anchor = alternate
                    if ((is_id and _proposed_key(line.text, primary["rec_text"])) or check_sign):
                        anchor = primary
                    if (_FIELD.fullmatch(primary["rec_text"]) and
                            primary["rec_text"] == alternate["rec_text"]):
                        anchor = max((primary, alternate), key=lambda r: r["rec_score"])
                    if not check_unit or wide["rec_score"] >= .93 or check_colon:
                        text = _choice(line.text, line.score, [anchor, wide], is_id, repeated=repeated)
                    if missing_role and text == line.text:
                        text = _recover_role(key, value, (alternate, wide)) or line.text
                        if text == line.text and _proposed_key(line.text, wide["rec_text"]):
                            last = next(stream, None)
                            if last:
                                text = _recover_role(key, value, (wide, last)) or line.text
            if text != line.text:
                head = _FIELD.fullmatch(text)
                if head and _label(head[1]) != head[1]:
                    text = _label(head[1])+text[len(head[1]):]
                selected[i] = text
            elif not _FIELD.fullmatch(line.text):
                return None
            elif (is_id and (_label(key) == key or len(key) <= 5)
                  and _ambiguous_code(key, value, (primary, alternate))):
                # Two failed row reads must not routinely trigger another
                # full detector pass on a sound, explicitly labelled ID.
                if (_ID.search(key) and _key_known(key)
                        and any(_compact(value) in _compact(v["rec_text"]) for v in (primary, alternate))):
                    continue
                # No upper-case ID was seen in either view. Keep the
                # original and the warning rather than running the page again.
                if not any(re.search(r"\b[A-Z]{1,10}-\d{2,12}\b", v["rec_text"])
                           for v in (primary, alternate)):
                    continue
                if _CODE.fullmatch(value) and _key_known(key):
                    # Evidence changing both parts of a valid ID is unsafe.
                    # Don't pay for another page read after rejecting it.
                    old_prefix, old_digits = value.split("-")
                    other = _FIELD.fullmatch(alternate["rec_text"])
                    if other and _CODE.fullmatch(other[2]):
                        prefix, digits = other[2].split("-")
                        if prefix != old_prefix and digits != old_digits:
                            continue
                return None
        else:
            return None
    text = "\n".join(selected)
    if conflict or text != first.raw:
        return _preview(first, text, "check-paddle-views")
    return first
