"""Reconcile conflicting short records with the first, unscaled PP-OCRv5 read."""
from dataclasses import replace
import re

from .paddle_review import _FIELD, _ID, _preview
from .panel import _UNITS, _key_known, _NUMBER, _isolated_reads, _restore, _one_change
from . import paddle_retry

_ID_VALUE = re.compile(r"[A-Za-z0-9]{1,5}-\d{2,10}")
_AMOUNT = re.compile(r"[+-]?\d{1,8}\.\d{1,5} +[A-Za-zµμ°%Ω/²³]{1,8}")
_SINGLE = re.compile(r"[A-Z]-\d{2,9}")


def _unique_id(lines):
    ids = []
    for index, line in enumerate(lines):
        field = _FIELD.fullmatch(line)
        if field and _ID_VALUE.fullmatch(field[2]):
            ids.append((index, field[1], field[2]))
    return ids[0] if len(ids) == 1 else None


def _native_rows(reader, frame, box):
    """Use two scales without learned stroke reconstruction."""
    import cv2
    x, y, right, bottom = box
    h, w = frame.shape[:2]
    if not (0 <= x < right <= w and 0 <= y < bottom <= h and 4 <= bottom-y <= 48):
        return
    patch = frame[y:bottom, x:right]
    for scale in (3, 4):
        view = cv2.resize(patch, None, fx=scale, fy=3, interpolation=cv2.INTER_CUBIC)
        observation = paddle_retry.recognize(reader, view)
        if observation:
            yield observation


def _number_conflict(source, candidate):
    x, y = _FIELD.fullmatch(source), _FIELD.fullmatch(candidate)
    if not x or not y or x[1] != y[1] or ":" not in source:
        return False
    if not _AMOUNT.fullmatch(x[2]) or not _AMOUNT.fullmatch(y[2]):
        return False
    a, b = _NUMBER.fullmatch(x[2]), _NUMBER.fullmatch(y[2])
    return (a[1] == b[1] and a[3] == b[3] and a[3] in _UNITS
            and len(a[2]) == len(b[2]) and a[2].index(".") == b[2].index(".")
            and sum(c != d for c, d in zip(a[2], b[2])) == 1)


def _same_number(source, readings):
    expected = _FIELD.fullmatch(source)
    if (len(readings) != 2 or min(r["rec_score"] for r in readings) < .86
            or max(r["rec_score"] for r in readings) < .95):
        return False
    for observation in readings:
        field = _FIELD.fullmatch(observation["rec_text"])
        if not field or field[1] != expected[1] or field[2].split() != expected[2].split():
            return False
    return True


def _visual_vote(frame, lines, index, source, candidate):
    """Keep a raw value on strong visual evidence. Unmatched fonts abstain."""
    from .panel_fit import _rows, _style, _rank
    measurements = _rows(frame, len(lines))
    if measurements is None:
        return None
    dark, rows = measurements
    style = _style(rows, lines, dark)
    if style is None:
        return None
    scores = _rank(rows[index], style, {source, candidate})
    if len(scores) != 2 or scores[0][0] > .003 or scores[1][0]-scores[0][0] < .001:
        return False
    return scores[0][1] == source


def _preserve_measurement_key(original, lines):
    """An enlarged image can damage a key while leaving the quantity intact."""
    if len(original) != len(lines):
        return
    for n, (x, y) in enumerate(zip(original, lines)):
        a, b = _FIELD.fullmatch(x), _FIELD.fullmatch(y)
        if (a and b and ":" in x and a[1] != b[1] and _key_known(a[1])
                and not _key_known(b[1]) and _one_change(a[1], b[1])
                and _AMOUNT.fullmatch(a[2]) and a[2].split() == b[2].split()):
            lines[n] = x


def _isolated_support(reader, frame, first, index, code):
    """Compare the entire ID, not just the disputed glyph at its start."""
    import cv2
    if not first.lines or [line.text for line in first.lines] != first.raw.splitlines():
        return False
    try:
        pixels = _restore(frame)
        if pixels is None:
            return False
        views = _isolated_reads(reader, pixels, first.lines[index].box)
        for _ in range(2):
            row = next(views, None)
            if (not row or row["rec_score"] < .97
                    or row["rec_text"].split(":")[-1].strip() != code):
                return False
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, cv2.error):
        return False
    return True


def _confirmed_letters(reader, frame, first, index, value, proposal):
    """Do not reject a prefix repair supported by two unfiltered row views."""
    if (not first.lines or [line.text for line in first.lines] != first.raw.splitlines()
            or value.split("-")[1] != proposal.split("-")[1]
            or not _one_change(value.split("-")[0], proposal.split("-")[0])):
        return False
    import cv2
    try:
        observations = list(_native_rows(reader, frame, first.lines[index].box))
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, cv2.error):
        return False
    if len(observations) != 2:
        return False
    for row in observations:
        field = _FIELD.fullmatch(row["rec_text"])
        if not field or not _ID.search(field[1]) or field[2] != proposal or row["rec_score"] < .95:
            return False
    return True


def _prefix(reader, frame, box, value):
    """Require the intact digits and two strong isolated readings for a joined prefix."""
    pixels = _restore(frame)
    if pixels is None:
        return None
    reads = _isolated_reads(reader, pixels, box)
    first, second = next(reads, None), next(reads, None)
    if not first or not second or min(first["rec_score"], second["rec_score"]) < .985:
        return None
    code = first["rec_text"]
    if code != second["rec_text"] or not re.fullmatch(r"[A-Z]{2}-\d{2,9}", code):
        return None
    prefix, tail = code.split("-")
    old, digits = value.split("-")
    if old in ("W", "M") and digits == tail:
        return code
    if (old == prefix[0] and len(digits) == len(tail)
            and [(a,b) for a,b in zip(digits, tail) if a != b] in ([], [("8","0")])):
        for row in _native_rows(reader, frame, box):
            if row["rec_score"] >= .95 and row["rec_text"].endswith(prefix+"-"+digits):
                return code
    return None


def _restore_key(reader, frame, line, key, value):
    """Check a damaged or truncated word against two independent crop sizes."""
    observations = list(_native_rows(reader, frame, line.box))
    if len(observations) != 2 or min(r["rec_score"] for r in observations) < .95:
        return None
    a, b = (_FIELD.fullmatch(r["rec_text"]) for r in observations)
    if not a or not b or a.groups() != b.groups() or a[2] != value:
        return None
    if (_key_known(a[1]) and _ID.search(a[1]) and _one_change(key, a[1])
            and (len(a[1]) > len(key) or not _key_known(key))):
        return a[1]+": "+value
    return None


def protect(reader, frame, first, result, *, enlarged=False):
    """Retain unscaled evidence even if the outer router chose enlargement."""
    if not first or not result or "paddle-retry-failed" in result.warnings:
        return result
    import cv2
    original, lines = first.raw.splitlines(), result.text.splitlines()
    if not (2 <= len(original) <= 6 and 2 <= len(lines) <= 6):
        return result
    if any("\t" in s or len(s) > 96 for s in original+lines):
        return result
    if enlarged:
        _preserve_measurement_key(original, lines)
        if lines != result.text.splitlines():
            result = _preview(replace(result, raw=first.raw, lines=first.lines),
                              "\n".join(lines), "check-paddle-views")
    source, current = _unique_id(original), _unique_id(lines)
    if not source:
        return result
    i, label, value = source
    if not current:
        # A letter at the end of an enlarged numeric suffix can turn a
        # complete ID into an unparseable one. Require the same key and row.
        if enlarged and i < len(lines) and _ID.search(label) and _key_known(label):
            damaged = _FIELD.fullmatch(lines[i])
            if (damaged and damaged[1] == label and ":" in original[i]
                    and re.fullmatch(r"[A-Za-z0-9]{1,5}-[A-Za-z0-9]{2,10}", damaged[2])
                    and _one_change(value.upper(), damaged[2].upper())):
                lines[i] = original[i]
                return _preview(replace(result, raw=first.raw, lines=first.lines),
                                "\n".join(lines), "check-paddle-views")
        return result
    j, new_label, new_value = current
    if not (_ID.search(label) and _key_known(label) and ":" in original[i]):
        if (i == j and not enlarged and first.lines and _ID.search(new_label)
                and [line.text for line in first.lines] == original
                and (not _key_known(new_label) or new_label.replace(" ", "") == label)):
            try:
                fixed = _restore_key(reader, frame, first.lines[i], new_label, new_value)
            except (OSError, ValueError, RuntimeError, TypeError, KeyError, cv2.error):
                fixed = None
            if fixed:
                lines[j] = fixed
                return _preview(result, "\n".join(lines), "check-paddle-views")
        return result
    if i != j:
        return result
    if not _ID.search(new_label) and label.replace(" ", "").lower() != new_label.replace(" ", "").lower():
        # The only code remains on the same line but its role was lost.
        # Do not carry an unrelated record across a layout change.
        if (enlarged and not _key_known(new_label) and len(original) == len(lines)
                and _one_change(value.split("-")[0], new_value.split("-")[0])
                and _one_change(value.split("-")[1], new_value.split("-")[1])):
            lines[j] = original[i]
            return _preview(replace(result, raw=first.raw, lines=first.lines),
                            "\n".join(lines), "check-paddle-views")
        return result
    if enlarged:
        if (label.replace(" ", "").lower() != new_label.replace(" ", "").lower()
                and not _one_change(label.lower(), new_label.lower())):
            return result
        result = replace(result, raw=first.raw, lines=first.lines)
        if (label.lower() == new_label.lower() or
                label.replace(" ", "").lower() == new_label.replace(" ", "").lower()):
            # A complete ID must not be overwritten by a single enlargement.
            if label.split() != new_label.split():
                lines[j] = original[i]
            elif value != new_value:
                # A strong fit for the enlarged candidate is independent
                # evidence. Otherwise retain the original complete value.
                if (not _visual_vote(frame, lines, j, lines[j], original[i])
                        and not (value.split("-")[1] == new_value.split("-")[1]
                                 and _isolated_support(reader, frame, first, i, new_value))
                        and not _confirmed_letters(reader, frame, first, i, value, new_value)):
                    lines[j] = original[i]
    if (value == new_value and label != new_label and
            re.sub(r"m(?= )", "n", label) == new_label):
        lines[j] = original[i]
    if (not enlarged and label == new_label and value != new_value
            and value.split("-")[1] == new_value.split("-")[1]):
        if (_visual_vote(frame, lines, i, original[i], lines[j])
                or (value[0].isalpha() and new_value.startswith("0")
                    and i < len(first.lines) and (first.lines[i].score or 0) >= .985
                    and _isolated_support(reader, frame, first, i, value))):
            lines[j] = original[i]
    if first.lines and [l.text for l in first.lines] == original:
        if (not enlarged and value == new_value and _SINGLE.fullmatch(value)
                and (value[0] in "WM" or (first.lines[i].score or 1) < .95)):
            try:
                candidate = _prefix(reader, frame, first.lines[i].box, value)
            except (OSError, ValueError, RuntimeError, TypeError, KeyError, cv2.error):
                candidate = None
            if candidate:
                lines[j] = new_label+": "+candidate
        if len(lines) == len(original):
            for n, (old, new) in enumerate(zip(original, lines)):
                if n != i and _number_conflict(old, new):
                    vote = _visual_vote(frame, lines, n, old, new)
                    if vote is not None:
                        if vote:
                            lines[n] = old
                        continue
                    try:
                        checks = list(_native_rows(reader, frame, first.lines[n].box))
                    except (OSError, ValueError, RuntimeError, TypeError, KeyError, cv2.error):
                        continue
                    alternatives = [_FIELD.fullmatch(r["rec_text"]) for r in checks]
                    proposed = _FIELD.fullmatch(new)[2]
                    if _same_number(old, checks) or (
                            len(checks) == 2 and (first.lines[n].score or 0) >= .93
                            and value == new_value and all(
                                field and field[2].split() != proposed.split()
                                for field in alternatives)):
                        lines[n] = old
    if lines != result.text.splitlines() or (enlarged and result.raw != result.text):
        return _preview(result, "\n".join(lines), "check-paddle-views")
    return result
