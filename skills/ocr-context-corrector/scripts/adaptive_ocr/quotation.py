"""Conservative opening-quote evidence for English column previews."""
import re

_DOUBLE = re.compile(r'["“”]')
_SOURCE = re.compile(r'[\d<>{}\\|=\x60]|https?://|(?:^|\s)\w+\(')


def _leading_curve(frame, height):
    """Inspect the two small strokes before the first uppercase character."""
    import cv2
    import numpy as np

    if height is None or not 9 <= height <= 80:
        return False
    h = int(round(height))
    gray = cv2.cvtColor(frame[:2*h, :3*h], cv2.COLOR_BGR2GRAY)
    ink = gray if np.median(gray) < 128 else 255-gray
    # Antialiasing can join a pair of straight strokes at one threshold.
    return all(_curved_strokes(ink, h, threshold) for threshold in (50, 100))


def _curved_strokes(ink, h, threshold):
    import cv2
    import numpy as np
    _, labels, stats, _ = cv2.connectedComponentsWithStats((ink > threshold).astype("uint8"))
    parts = sorted((int(x), int(y), int(w), int(t), i)
                   for i, (x, y, w, t, area) in enumerate(stats[1:], 1)
                   if area >= 2 and y < h)
    if not parts:
        return False
    x, y, w, t, i = parts[0]
    if x > .45*h or y > .45*h or not 3 <= t <= .56*h:
        return False
    strokes = [parts[0]]
    if len(parts)>1:
        a, b, c, d, _ = parts[1]
        if abs(b-y)<=1 and abs(t-d)<=1 and a-x-w<=max(1, .22*h) and d>=3:
            strokes.append(parts[1])
    width = strokes[-1][0]+strokes[-1][2]-x
    if not .75*t <= width <= min(2.4*t, .9*h):
        return False
    # A vertical pair changes little from row to row. Check both strokes
    # separately if the connected components have not touched.
    for a,b,c,d,index in strokes:
        block = ink[b:b+d,a:a+c]*(labels[b:b+d,a:a+c]==index)
        mass = block.sum(axis=1)
        if mass.min() < 50:
            return False
        centers = (block*np.arange(c)).sum(axis=1)/mass
        if float(np.ptp(centers)) < max(.80, d*.15):
            return False
    return True


def quote_preview(frame, text, height):
    """Only change a matched first pair. Do not add or remove punctuation."""
    s = text.strip()
    if (not s.startswith(('"', '“')) or len(s.split()) < 5 or _SOURCE.search(s)
            or not s[1:2].isupper()):
        return text, ()
    marks = list(_DOUBLE.finditer(s))
    if len(marks) % 2 or any(m[0] == ('”' if i%2 == 0 else '“')
                             for i,m in enumerate(marks)):
        return text, ("check-quote-pair",)
    end = marks[1].start()
    if end < 3 or s[end-1] not in ".,!?:;…" or (s[end+1:] and not s[end+1].isspace()):
        return text, ()
    if s[0]=="“" and s[end]=="”":
        return text, ()
    if not _leading_curve(frame, height):
        return text, ("check-quote-pair",) if s[0]!=s[end] else ()
    return "“"+s[1:end]+"”"+s[end+1:], ("quote-preview",)
