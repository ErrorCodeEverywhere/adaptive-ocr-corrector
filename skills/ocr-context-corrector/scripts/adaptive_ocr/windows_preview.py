"""Word-level review using only observations from the same Windows reader."""
from collections import Counter
from dataclasses import replace
import re

from .image import ImageResult, _warnings
from .safeguards import lexicon

_PROTECTED = re.compile(r"\d|[@/\\$£€¥%]|[A-Z]{2,}|[a-z][A-Z]|[<>={}\x60_]")
_LETTERS = re.compile("[A-Za-z]+")


def _known(word):
    word = word.lower()
    words = lexicon()
    if word in words or word in ("i","a"):
        return True
    if len(word) >= 5:
        for suffix in ("s","ed","es","ing","ly"):
            if word.endswith(suffix):
                stem = word[:-len(suffix)]
                if stem in words or stem+"e" in words:
                    return True
    return False


def _grade(text):
    """Use dictionary coverage only as a tie breaker among observed strings."""
    parts = _LETTERS.findall(text)
    letters = sum(map(len, parts))
    hits = sum(len(w) for w in parts if _known(w))
    noise = sum(not c.isalnum() and c not in ".,-()?!;:'" for c in text)
    return (2*hits-letters-noise)/(len(text)+1)


def _select(options, *, visible_gap=False):
    # Index zero is the normal read. Preserve critical strings and real words.
    first = options[0]
    forms = ["".join(s.split()) for s in options]
    raw = forms[0]
    if _PROTECTED.search(raw) or raw.isupper() or (raw.isalpha() and _known(raw)):
        return first
    counts = Counter(v for v in forms if v)
    best, winner = float("-inf"), first
    for i, text in enumerate(forms):
        if not text:
            continue
        if i:
            if not text.isascii() or re.search(r"\d|[@/\\$%]",text):
                continue
            if raw and (abs(len(text)-len(raw)) > max(2,.3*len(raw)) or _PROTECTED.search(text)):
                continue
            if not raw and sum(counts.values()) < 2:
                # A long run can be dropped entirely by the native reader.
                # Only surface it in the preview over a verified ink gap.
                if not visible_gap or sum(c.isalpha() for c in text) < 6:
                    continue
        # Prefer the normal view. Both normalized views share a filter, so a
        # match between them alone is weaker than agreement across filters.
        score = 2.4*_grade(text) + .6*counts[text] + .05*len(text)
        score += .9 if i == 0 else -.5 if i >= 3 else 0
        if score > best:
            best, winner = score, options[i]
    return winner


def _rows(views):
    """Find line centers from taller words before assigning punctuation."""
    words = [(i, *word) for i, view in enumerate(views) for word in view]
    centers = []
    for _, _, _, top, _, bottom in sorted(words, key=lambda w: w[3]-w[5]):
        mid = (top+bottom)/2
        if bottom-top >= 2 and not any(abs(mid-c)<4 for c in centers):
            centers.append(mid)
    if not centers:
        return []
    centers.sort()
    rows = [[] for _ in centers]
    for word in words:
        mid = (word[3]+word[5])/2
        index = min(range(len(rows)), key=lambda j: abs(centers[j]-mid))
        rows[index].append(word)
    return rows


def _visible(frame, boxes):
    """Check the source before restoring a word seen in only one alternate."""
    import numpy as np
    if frame is None or len(boxes) != 1:
        return False
    _, text, x, y, u, v = boxes[0]
    if u-x < 1.4*len(text) or v-y < 2:
        return False
    region = frame[max(0,int(y)):int(v)+1, max(0,int(x)):int(u)+1, 1]
    if not region.size:
        return False
    return np.count_nonzero((region < 177).any(axis=0)) >= .45*region.shape[1]


def _combine(views, frame=None):
    """Allow adjacent words in one view to match a single joined word in another."""
    lines = []
    for row in _rows(views):
        groups = []
        right = None
        for box in sorted(row,key=lambda w: w[2]):
            i, word, left, _, end, _ = box
            if right is None or left >= right-.5:
                groups.append([])
            groups[-1].append(box)
            right = max(end,right or 0)
        line = []
        for group in groups:
            options = [[] for _ in views]
            for i, word, *_ in group:
                options[i].append(word)
            gap = not options[0] and _visible(frame, group)
            line.append(_select([" ".join(words) for words in options], visible_gap=gap))
        if any(line):
            lines.append(" ".join(word for word in line if word))
    return "\n".join(lines)


def _map(words, sx, sy):
    return [(word.text, (word.box[0]-32)/sx, (word.box[1]-32)/sy,
             (word.box[2]-32)/sx, (word.box[3]-32)/sy) for word in words]


def review_ink(frame):
    import cv2
    import numpy as np
    from .stroke_filter import restore
    return restore(*cv2.split(frame.astype(np.float32)),profile="review")


def _alternates(frame, restored, ink=None):
    import cv2
    import numpy as np
    h,w = frame.shape[:2]
    for gain, scale in ((1,5),(.8,4)):
        gray = restored if gain == 1 else (255-gain*(255-restored.astype(np.float32))).astype(np.uint8)
        yield cv2.resize(gray, (w*scale,h*scale), interpolation=cv2.INTER_CUBIC),scale,scale
    ink = ink.result() if ink is not None else review_ink(frame)
    yield np.clip(255-255*ink,0,255).astype(np.uint8),4,4
    gray = np.clip(255-255*ink*1.15,0,255).astype(np.uint8)
    wide = cv2.resize(gray,(int(w*4*1.15),h*4),interpolation=cv2.INTER_CUBIC)
    yield wide,wide.shape[1]/w,4


def _review(first, views, frame):
    if not views[0] or any(len(words)>160 for words in views):
        return first
    preview = _combine(views, frame)
    if not preview.strip() or preview == first.raw:
        return first
    return replace(first, text=preview, review_required=True,
                   warnings=first.warnings+("windows-word-preview",))


def _first(lines, plan):
    raw = "\n".join(line.text for line in lines)
    flags = _warnings(raw)
    return ImageResult(raw,raw,plan,lines,None,not raw.strip() or bool(flags),flags)


def review_words(engine, frame, prepared, plan, restored, *, ink=None):
    """Keep first-pass lines and boxes intact. Alternatives affect only the preview."""
    import cv2
    primary = (plan.horizontal_scale or plan.scale, plan.scale)
    if callable(getattr(engine,"windows_views",None)):
        try:
            # The desktop and monochrome paths always replicate one gray plane.
            frames = [prepared[:,:,0]]
            scales = [primary]
            for gray,sx,sy in _alternates(frame, restored, ink):
                frames.append(cv2.copyMakeBorder(gray,32,32,32,32,cv2.BORDER_CONSTANT,value=255))
                scales.append((sx,sy))
            results = engine.windows_views(frames)
            if len(results)!=len(frames):
                raise ValueError("Incomplete Windows OCR batch")
            first = _first(results[0][0],plan)
            views = [_map(words,*scale) for (_,words),scale in zip(results,scales)]
            return _review(first,views,frame)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, cv2.error):
            # A limited host may not support concurrent recognition. Keep the
            # original series of independent reads as the compatibility path.
            pass
    lines, words = engine.windows_details(prepared)
    first = _first(lines,plan)
    if not words or len(words)>160:
        return first
    views = [_map(words,*primary)]
    try:
        for gray,sx,sy in _alternates(frame, restored):
            padded = cv2.copyMakeBorder(gray,32,32,32,32,cv2.BORDER_CONSTANT,value=255)
            _, words = engine.windows_details(cv2.cvtColor(padded,cv2.COLOR_GRAY2BGR))
            views.append(_map(words,sx,sy))
        return _review(first,views,frame)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, cv2.error):
        return first
