"""Check short PP-OCRv5 previews by fitting pooled ink to bounded text variants.

The table stores three vertical ink moments per column and character advances.
Infer a shared style from several already-read words. Never use a filename,
layout template or user-supplied answer to infer the font or select a value.
"""
from functools import lru_cache
from itertools import product
from pathlib import Path
import re

import numpy as np

from .panel import _UNITS, _key_known
from .paddle_review import _preview
from .windows_preview import _known

_ROLE = re.compile(r"\b(id|sku|code|serial|ref|tag|lot|batch|no|part|model)$", re.I)
_KEY = r"([a-zA-Z][ a-zA-Z0-9]{1,20}?)(?:\s*[:;]{1,2}\s*| +)"
_IDENTIFIER = re.compile(_KEY + r"([a-zA-Z0-9]{1,4})[-· ](\d{2,9})")
_AMOUNT = re.compile(_KEY + r"([+•-]?)\s*(\d{1,7}(?:[.,]\d{1,4})?)\s*([a-zA-Zµ%#*λ]{0,6})")
_GROUPS = ("0OD", "1IJLl", "S5", "B8", "6G", "2Z", "7T")
_JOINED = {"W": ("VV", "VW", "WV", "VN", "NV", "VU", "UV", "VY", "VJ", "VI", "IV", "NN"),
           "M": ("AA", "NN", "RN"), "VV": ("W",), "AA": ("M",)}


@lru_cache(maxsize=1)
def _library():
    with np.load(Path(__file__).with_name("font_checks.npz"), allow_pickle=False) as z:
        return z["chars"].item(), z["features"].astype(np.float32)/64, z["widths"]


def _rows(frame, count):
    bg = np.median(frame, axis=(0, 1))
    delta = np.abs(frame.astype(np.float32)-bg)
    if np.count_nonzero(np.ptp(delta, axis=2) > 40) < .012*frame.shape[0]*frame.shape[1]:
        return None
    dark = bg.mean() < 128
    gray = delta.mean(axis=2) / max(100, 240-bg.mean() if dark else bg.mean()-36)
    gray[:, 0] = gray[:, -1] = 0
    y = np.flatnonzero((gray > .24).any(axis=1))
    rows = []
    for band in np.split(y, np.flatnonzero(np.diff(y) > 2)+1):
        if len(band) < 3:
            continue
        if band[-1]-band[0] > 13:
            return None
        start = max(0, band[0]-1)
        patch = gray[start:band[-1]+2]
        columns = np.flatnonzero((patch > .22).any(axis=0))
        if len(columns) < 4:
            return None
        # Evaluate several vertical alignments, including ascenders.
        pos = np.arange(len(patch)) - (band[0]-start) - 2.5
        pos = (pos[None, :] - np.array([0, 1, -1, 2])[:, None])/2
        moments = np.stack((np.ones_like(pos), pos, pos*pos), axis=1).astype(np.float32)
        obs = (moments @ patch).transpose(0, 2, 1)
        rows.append(np.pad(obs[:, columns[0]:columns[-1]+1], ((0, 0), (4, 4), (0, 0))))
    return (int(dark), rows) if len(rows) == count else None


@lru_cache(maxsize=32)
def _anchors(word, dark):
    """Lay out a short observed word in the available styles and subpixel phases."""
    chars, features, widths = _library()
    count = len(widths)//2
    styles = np.repeat(np.arange(count*dark, count*(dark+1)), 8)
    x = np.tile(np.arange(8, dtype=np.float32)*.125, count) + 4
    projected = np.zeros((len(styles), 80, 3), dtype=np.float32)
    slots = np.arange(len(styles))[:, None]
    offsets = np.arange(16)
    for c in word:
        idx = chars.index(c)
        phase = np.rint(x*8).astype(int)
        projected[slots, np.minimum(phase//8, 64)[:, None]+offsets] += features[styles, idx, phase%8]
        x += widths[styles, idx]
    mask = (np.arange(49)[None, :] < (x-4)[:, None]-.25).astype(np.float32)
    ref = (projected[:, 6:55]*mask[:, :, None]).reshape(len(styles), -1)
    return ref, mask, np.maximum(1, np.square(ref).sum(axis=1))


def _style(rows, lines, dark):
    losses = []
    for obs, line in zip(rows, lines):
        word = re.match(r"[A-Za-z][a-zA-Z ]{2,6}", line)
        if not word or len(word[0].rstrip()) < 3:
            continue
        ref, mask, norm = _anchors(word[0].rstrip(), dark)
        obs = np.pad(obs, ((0, 0), (2, 54), (0, 0)))
        targets = np.concatenate([obs[:, i:i+49] for i in (4, 5, 6, 7)])
        dots = np.einsum("ij,kj->ik", ref, targets.reshape(len(targets), -1))
        energy = np.einsum("ij,kj->ik", mask, np.square(targets).sum(axis=2))
        error = np.maximum(0, 1 + (energy-2*dots)/norm[:, None])
        losses.append(np.sqrt(error.reshape(-1, 8*len(targets)).min(axis=1)))
    if len(losses) < 2:
        return None
    errors = np.sort(losses, axis=0)
    cost = errors[0]+.3*errors[1]
    best = int(cost.argmin())
    return best + dark*len(cost) if cost[best] <= .29 else None


def _rank(row, style, candidates):
    """Return the best contrast-normalised distance for each whole-row proposal."""
    chars, features, widths = _library()
    words = sorted(set(candidates))
    size = max(map(len, words))
    indices = np.array([[max(0, chars.find(c)) for c in word.ljust(size)] for word in words])
    advances = widths[style, indices]
    length = advances.sum(axis=1) - (size-np.array(list(map(len, words))))*widths[style, 0]
    dim = row.shape[1]
    ids = np.flatnonzero(abs(length-(dim-8)) <= 5)
    if not ids.size:
        return []
    indices = indices[ids]
    x = np.rint(np.cumsum(advances[ids], axis=1)*8).astype(int)
    x = np.pad(x[:, :-1], ((0, 0), (1, 0)))
    ticks = np.arange(8)
    x = x[:, None, :]+ticks[None, :, None]
    images = np.zeros((len(ids), 8, dim+24, 3), dtype=np.float32)
    i = np.arange(len(ids))[:, None, None]
    j = ticks[None, :, None]
    q = np.arange(16)
    for k in range(size):
        loc = x[:, :, k]
        images[i, j, np.minimum(loc//8, dim+7)[:, :, None]+q] += features[style, indices[:, k, None], loc%8]
    projected = images[:, :, :dim-4].reshape(len(ids)*8, -1)
    targets = np.concatenate([row[:, k:k+dim-4] for k in range(5)]).reshape(20, -1)
    products = np.einsum("ij,kj->ik", projected, targets)
    norm = np.sqrt(np.outer(np.square(projected).sum(axis=1), np.square(targets).sum(axis=1)))
    errors = (1-products/np.maximum(1., norm)).reshape(len(ids), 8, 20).min(axis=(1, 2))
    return sorted((float(error), words[i]) for error, i in zip(errors, ids))


def _choose(row, style, source, alternatives, limit=.026):
    candidates = {source} | {item for item in alternatives if len(item) <= 36}
    if len(candidates) <= 1:
        return source
    scores = _rank(row, style, candidates)
    if not scores or scores[0][1] == source:
        return source
    error, answer = scores[0]
    current = next((v for v, text in scores if text == source), .2)
    margin = scores[1][0]-error if len(scores) > 1 else .1
    if error < limit and margin > .001 and (current-error > .003
            or error < .0006 and current-error > .0018):
        return answer
    return source


def _keys(label, is_id):
    yield label
    parts = label.split()
    single = is_id and len(parts) == 1 and not _ROLE.search(label)
    if single:
        yield label+" ID"
        if not label.endswith("ID") and label.isalpha() and len(label) >= 3:
            for c in "abcdefghijklmnopqrstuvwxyz":
                if _known(label+c):
                    yield label+c+" ID"
        if label.endswith("D"):
            yield label[:-1]+" ID"
        if label.endswith("ID"):
            yield label[:-2]+" ID"
    if is_id and len(parts) == 2 and _ROLE.fullmatch(parts[1]) and len(parts[0]) >= 3:
        for c in "abcdefghijklmnopqrstuvwxyz":
            if _known(parts[0]+c):
                yield parts[0]+c+" "+parts[1]
    if label.endswith("1"):
        yield label[:-1]+"l"
    if label.endswith("c"):
        yield label[:-1]
    for i, word in enumerate(parts):
        if (not word.isalpha() or not 3 <= len(word) <= 12
                or _known(word) and not (single and word.endswith("D"))):
            continue
        alternatives = set()
        for j in range(len(word)+1):
            for c in "abcdefghijklmnopqrstuvwxyz":
                for alt in (word[:j]+c+word[j+1:], word[:j]+c+word[j:]):
                    if _known(alt):
                        alternatives.add(alt.title() if word[0].isupper() else alt.lower())
        for alt in sorted(alternatives)[:28]:
            yield " ".join(parts[:i]+[alt]+parts[i+1:])
            if single:
                yield alt+" ID"
        break


def _prefixes(token):
    yield token
    yield token.upper()
    if len(token) <= 2:
        groups = [next((s for s in _GROUPS if x in s), x.upper()) for x in token]
        for combo in product(*groups):
            if all(x == y or x.upper() == y or ((x.isdigit() or x == "l") and y.isupper())
                   or (x in "OD" and y == "0") for x, y in zip(token, combo)):
                yield "".join(combo)
    if len(token) == 1:
        yield token*2
    if len(token) == 2 and token[0] in "CODQB":
        yield "0"+token[1]
    yield from _JOINED.get(token, ())
    if len(token) == 3:
        for i in range(3):
            yield token[:i]+token[i+1:]


def _counter(text):
    for i, char in enumerate(text):
        if char == "8":
            yield text[:i]+"0"+text[i+1:]


def _code(row, style, source, match):
    key, prefix, digits = match.groups()
    value = prefix+"-"+digits
    chosen = _choose(row, style, source, (k+": "+value for k in _keys(key, True)),
                     .035 if ":" not in source else .026)
    if chosen == source and not _key_known(key):
        candidates = {k+": "+value for k in _keys(key, True) if _key_known(k)}
        if candidates:
            ranked = _rank(row, style, candidates | {source})
            if (len(ranked) >= 2 and ranked[0][0] < .0004
                    and ranked[1][0] > 5*ranked[0][0] and ranked[1][0]-ranked[0][0] > .0009):
                chosen = ranked[0][1]
    if chosen != source:
        key = chosen.split(":")[0]
    candidate = _choose(row, style, chosen, (key+": "+p+"-"+digits for p in _prefixes(prefix)), .009)
    if candidate != chosen:
        prefix = candidate.split(": ")[1].split("-")[0]
    return _choose(row, style, candidate, (key+": "+prefix+"-"+n for n in _counter(digits)), .003)


def _points(digits):
    yield digits
    if "," in digits:
        yield digits.replace(",", ".")
    elif digits.isdigit() and 3 <= len(digits) <= 6:
        yield digits[:-2]+"."+digits[-2:]
        yield digits[:-1]+"."+digits[-1:]


def _quantity(row, style, source, match):
    key, sign, number, unit = match.groups()
    value = sign+number+" "+unit
    chosen = _choose(row, style, source, (k+": "+value for k in _keys(key, False)))
    if chosen != source:
        key = chosen.split(":")[0]
    changed = _choose(row, style, chosen, (key+": "+s+n+" "+unit for n in _points(number)
                                           for s in ("", "+", "-")), .015)
    if changed != chosen:
        amount = changed.split(": ")[1].split(" ")[0]
        sign = amount[0] if amount[0] in "+-" else ""
        number = amount[len(sign):]
    if unit not in _UNITS or unit in ("m", "mm", "V", "W", "A"):
        units = _UNITS if unit not in _UNITS else {u for u in _UNITS if u.startswith(unit) or u == "m"+unit or u == unit.removeprefix("m")}
        better = _choose(row, style, changed, (key+": "+sign+number+" "+u for u in units
                                              if u in _UNITS and u.isascii()), .016 if unit not in _UNITS else .004)
        if better != changed:
            unit = better.split(" ")[-1]
        changed = better
    return _choose(row, style, changed, (key+": "+sign+n+" "+unit for n in _counter(number)), .003)


def _original_label(source, preview):
    """Keep an intact, known label when a reread only damages a word."""
    before = _IDENTIFIER.fullmatch(source)
    after = _IDENTIFIER.fullmatch(preview)
    if (before and after and before.groups()[1:] == after.groups()[1:]
            and _ROLE.search(before[1]) and _key_known(before[1]) and ":" in source
            and not _key_known(after[1])):
        return before[1]+": "+after[2]+"-"+after[3]
    return preview


def _original_number(row, style, source, preview):
    """Prefer the observed original over a one-digit edit when ink favours it."""
    before, after = _IDENTIFIER.fullmatch(source), _IDENTIFIER.fullmatch(preview)
    if not (before and after and before[2] == after[2] and len(before[3]) == len(after[3])
            and sum(x != y for x, y in zip(before[3], after[3])) == 1):
        return preview
    candidate = after[1]+": "+after[2]+"-"+before[3]
    scores = _rank(row, style, {candidate, preview})
    if (len(scores) == 2 and scores[0][1] == candidate and scores[0][0] <= .004
            and scores[1][0]-scores[0][0] >= .00075):
        return candidate
    return preview


def check(frame, result):
    lines = result.text.splitlines()
    if not 2 <= len(lines) <= 6 or any(len(s) > 48 or "\t" in s for s in lines):
        return result
    original = result.raw.splitlines()
    if len(lines) == len(original):
        lines = [_original_label(x, y) for x, y in zip(original, lines)]
        if lines != result.text.splitlines():
            result = _preview(result, "\n".join(lines), "check-paddle-views")
    parsed = [re.sub(r"^([A-Z]?[a-z]{2,16})([A-Z]{1,3}-\d{2,9})$", r"\1 \2", line) for line in lines]
    ids = [(i, m) for i, s in enumerate(lines)
           if (m := _IDENTIFIER.fullmatch(parsed[i])) and ("-" in s or "·" in s or _ROLE.search(m[1]))]
    values = [(i, m) for i, s in enumerate(lines)
              if (m := _AMOUNT.fullmatch(s)) and not _ROLE.search(m[1])
              and (m[4] or not m[3].isdigit())]
    if len(ids) != 1 or len(values) > 1:
        return result
    i, identifier = ids[0]
    if not values:
        # A badly damaged neighbouring measurement makes the proposed
        # digit edit less trustworthy. Require a strong fit to the raw ID.
        if (len(lines) != len(original) or lines[i] == original[i]
                or not any(re.search(r"[:;] *[+−-]?\d+[.,]\d+ +\S+", s) for s in lines)):
            return result
    elif i == values[0][0]:
        return result
    measurements = _rows(frame, len(lines))
    if measurements is None:
        return result
    dark, rows = measurements
    style = _style(rows, lines, dark)
    if style is None:
        return result
    if not values:
        lines[i] = _original_number(rows[i], style, original[i], lines[i])
    else:
        j, amount = values[0]
        lines[i] = _code(rows[i], style, lines[i], identifier)
        lines[j] = _quantity(rows[j], style, lines[j], amount)
    if lines == result.text.splitlines():
        return result
    return _preview(result, "\n".join(lines), "check-paddle-views")
