"""Check short, ambiguous PP-OCRv5 fields against column ink measurements.

The packaged table stores vertically pooled ink statistics, not glyph images.
Match only alternatives to an observed ID or a damaged measurement. Nothing
here identifies arbitrary lines or takes a lexicon, font name or answer key.
"""
from functools import lru_cache
from itertools import product
from pathlib import Path
import re

import numpy as np

from .paddle_review import _FIELD, _ID, _preview
from .panel import _UNITS, _key_known

_PREFIX = re.compile(r"([A-Za-z0-9]{1,2})-(\d{2,12})")
_READING = re.compile(r"([+−-]?)\s*(\d{1,9}[.,]\d{1,6})\s*([A-Za-zµμ°%Ω/²³#*0-9]{0,8})")
_SIMILAR = ("0ODQ", "1IJL", "5S", "8B", "2Z", "6G", "7T")
_JOINED = {"W": ("VV", "VN", "VY"), "M": ("AA", "NN"), "VV": ("W",), "AA": ("M",)}


def profile(patch):
    """Pool total ink and top/bottom imbalance, aligned to the visible edges."""
    patch = patch / max(patch.max(), 1.e-4)
    mask = patch > .22
    if not mask.any():
        return None
    xs = np.flatnonzero(mask.any(axis=0))
    ys = np.flatnonzero(mask.any(axis=1))
    crop = patch[ys[0]:ys[-1]+1, xs[0]:xs[-1]+1]
    height, width = crop.shape
    if not 3 <= height <= 13 or width > 25:
        return None
    mid = height // 2
    total = crop.sum(axis=0) * 24
    bias = crop[:mid].sum(axis=0) - crop[-mid:].sum(axis=0)
    return height, np.stack((total, 96+bias*22), axis=1).clip(0, 255).round().astype(np.uint8)


@lru_cache(maxsize=1)
def _library():
    with np.load(Path(__file__).with_name("panel_profiles.npz"), allow_pickle=False) as z:
        index = z["info"].astype(np.int32)
        labels = z["labels"].tolist()
        data = z["data"].reshape(-1, 2)
    ends = np.r_[0, index[:, 2].cumsum()]
    ranges = np.searchsorted(index[:, 0], np.arange(len(labels)+1))
    lookup = {label: (index[start:stop], ends[start:stop])
              for label, start, stop in zip(labels, ranges, ranges[1:])}
    return lookup, data


def _match(row, candidates, dark, *, right=False, entire=False):
    """Reject weak matches and close ties, including ambiguous O/0 pairs."""
    lookup, data = _library()
    observed = {}
    scores = []
    for candidate in sorted(candidates):
        if candidate not in lookup:
            continue
        info, offsets = lookup[candidate]
        best = float("inf")
        for width in np.unique(info[:, 2]):
            if width > row.shape[1] or (entire and width != row.shape[1]):
                continue
            if width not in observed:
                observed[width] = profile(row[:, -width:] if right else row[:, :width])
            desc = observed[width]
            if desc is None or len(desc[1]) != width:
                continue
            height, features = desc
            indices = offsets[(info[:, 2] == width) & (info[:, 1] == height) & (info[:, 3] == dark)]
            if not indices.size:
                continue
            options = data[indices[:, None] + np.arange(width)].astype(np.float32)
            error = np.square(options-features).mean(axis=(1, 2)).min() ** .5
            best = min(best, float(error))
        scores.append((best, candidate))
    if len(scores) < 2:
        return None
    scores.sort()
    error, winner = scores[0]
    gap = scores[1][0] - error
    if (error <= 2.5 and gap >= 1.5) or (error <= 4.8 and gap >= 5):
        return winner
    return None


def _alternatives(prefix):
    if not re.fullmatch(r"[A-Za-z0-9]{1,2}", prefix):
        return set()
    upper = prefix.upper()
    choices = [next((group for group in _SIMILAR if ch in group), ch) for ch in upper]
    options = {"".join(pair) for pair in product(*choices)}
    options.update(_JOINED.get(upper, ()))
    if len(upper) == 1:
        options.add(upper*2)
    if prefix != upper:
        if len(set(upper)) != 1:
            return set()
        options.add(prefix.lower())
    return {x+"-" for x in options}


def _bands(frame, count):
    """Use only small, high-contrast, subpixel-rendered horizontal records."""
    bg = np.median(frame, axis=(0, 1))
    delta = np.abs(frame.astype(np.float32)-bg)
    if np.count_nonzero(np.ptp(delta, axis=2) > 40) < .012*frame.shape[0]*frame.shape[1]:
        return None
    image = delta.mean(axis=2)[:, 1:-1]
    if image.max() < 100:
        return None
    y = np.flatnonzero((image > image.max()*.30).any(axis=1))
    rows = []
    for band in np.split(y, np.flatnonzero(np.diff(y) > 2)+1):
        if len(band) < 3:
            continue
        if band[-1]-band[0] > 12:
            return None
        crop = image[max(0, band[0]-1):band[-1]+2]
        rows.append(crop/max(1., crop.max()))
    return (rows, bg.mean() < 128) if len(rows) == count else None


def _after_label(row):
    cols = np.flatnonzero((row > .22).any(axis=0))
    if len(cols) < 10:
        return None
    span = cols[-1]-cols[0]+1
    gaps = [(b-a-1, b) for a, b in zip(cols, cols[1:])
            if b-a > 1 and .32 < (b-cols[0])/span < .75]
    if gaps:
        gap, start = max(gaps)
        if gap >= 1:
            return row[:, start:cols[-1]+1]
    return None


def _check_unit(row, match, dark):
    sign, digits, unit = match.groups()
    if unit.isdecimal():
        return None
    if unit not in _UNITS:
        # Only replace an unrecognised fragment at a distinct word boundary.
        cols = np.flatnonzero((row > .22).any(axis=0))
        if len(cols) < 10:
            return None
        gaps = np.flatnonzero(np.diff(cols) >= 3)
        if not gaps.size:
            return None
        tail = row[:, cols[gaps[-1]+1]:cols[-1]+1]
        if not 2 <= tail.shape[1] <= 20:
            return None
        unit = _match(tail, _UNITS, dark, right=True, entire=True)
        if not unit:
            return None
    return sign+digits+" "+unit


def _label_stem(row, key, dark):
    """Verify a missing final stem before a separate role such as code or ID."""
    words = key.split()
    if len(words) != 2 or len(words[0]) < 4 or not words[0].endswith("n"):
        return key
    longer = words[0][:-1]+"m "+words[1]
    if not _key_known(longer):
        return key
    cols = np.flatnonzero((row > .22).any(axis=0))
    gaps = np.flatnonzero(np.diff(cols) >= 3)
    if len(gaps) < 2:
        return key
    word = row[:, cols[0]:cols[gaps[0]]+1]
    if _match(word, ("m", "n"), dark, right=True) == "m":
        return longer
    return key


def review_fields(frame, result):
    """Refine a preview only. Keep original lines and require human review."""
    lines = result.text.splitlines()
    if not 2 <= len(lines) <= 6 or any("\t" in s or len(s) > 96 for s in lines):
        return result
    # Only join a split value when the physical row count also supports it.
    splits = [i for i in range(len(lines)-1) if lines[i].endswith(":")
              and _key_known(lines[i][:-1]) and _READING.fullmatch(lines[i+1])]
    if len(splits) == 1:
        n = splits[0]
        lines[n:n+2] = [lines[n]+" "+lines[n+1]]
    ids, values = [], []
    for i, line in enumerate(lines):
        field = _FIELD.fullmatch(line)
        if not field:
            continue
        key, value = field.groups()
        code = _PREFIX.fullmatch(value)
        if code and _ID.search(key):
            ids.append((i, key, code))
        elif not _ID.search(key):
            number = _READING.fullmatch(value)
            if number:
                values.append((i, key, number))
    if len(ids) != 1 or len(values) != 1:
        return result
    i, key, code = ids[0]
    j, label, number = values[0]
    opts = _alternatives(code[1])
    measurements = _bands(frame, len(lines))
    if measurements is None:
        return result
    rows, dark = measurements
    crop = _after_label(rows[i])
    stem = _label_stem(rows[i], key, dark)
    if stem != key:
        lines[i] = stem+lines[i][len(key):]
    if crop is not None and len(opts) > 1:
        winner = _match(crop, opts, dark)
        if winner and winner[:-1] != code[1] and winner[0].isupper():
            lines[i] = stem+": "+winner+code[2]
    quantity = _check_unit(rows[j], number, dark)
    if quantity and quantity != number[0] and _key_known(label):
        lines[j] = label+": "+quantity
    text = "\n".join(lines)
    return result if lines == result.text.splitlines() else _preview(result, text, "check-paddle-views")
