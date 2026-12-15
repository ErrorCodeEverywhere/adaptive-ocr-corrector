"""Cheap coverage checks before optional OCR retries. Never proposes text."""
from statistics import median


def _width(text):
    units = 0.0
    for char in " ".join(text.split()):
        if char in " iltI.,()[]:;/!1":
            units += .55
        elif char in "MWmw":
            units += 1.45
        else:
            units += 1
    return units


def _ink_profile(frame, filled):
    import numpy as np
    import cv2

    heights = []
    lengths = []
    for _, _, (x,y,u,v), _ in filled:
        patch = cv2.cvtColor(frame[y:v,x:u], cv2.COLOR_BGR2GRAY)
        ink = patch < min(190, int(patch.max()) - 32)
        ys = np.flatnonzero(ink.any(axis=1))
        if not len(ys):
            return None
        length = 0
        for band in np.split(ys, np.flatnonzero(np.diff(ys)>2)+1):
            if len(band)<3:
                continue
            span = np.flatnonzero(ink[band].any(axis=0))
            length += int(span[-1]-span[0]+1)
            heights.append(len(band))
        if not length:
            return None
        lengths.append(length)
    return median(heights), lengths


def _schedule(frame, raw, filled, inferred):
    """Return skip, probe, or retry. The complete path handles uncertain cases."""
    if inferred or any(not c.isascii() and c.isalnum() for c in raw) or not raw.strip():
        return "retry"
    tokens = raw.split()
    if len(tokens)<len(filled):
        return "retry"
    if len(filled)>1 and all(c[-1]==1 for c in filled):
        return "retry"
    profile = _ink_profile(frame, filled)
    if not profile:
        return "retry"
    height, lengths = profile
    coverage = _width(raw)*height/sum(lengths)
    rows = filled[-1][0][0]+1
    visual_lines = len(raw.strip().splitlines())
    # A line reader sometimes turns upright grid rules into standalone bars.
    # The conservative full pass cannot safely delete those characters.
    if "|" in tokens and len(filled) > 2 and coverage >= 1.2:
        return "skip"
    if coverage < 1.26:
        return "retry"
    # With only a wrapped last column there is no later label to interleave.
    # Probe the short labels before paying for a long final cell.
    if rows == 1 and all(c[3] == 1 for c in filled[:-1]):
        if len(filled) == 1:
            return "skip"
        if lengths[-1] > 2*sum(lengths[:-1]):
            # Short labels up front and a long description at the end.
            # Only spend a probe if a leading label cannot be accounted for.
            if height >= 6 and len(tokens) > len(filled):
                complete = True
                for cell, width, word in zip(filled[:-1], lengths, tokens):
                    ratio = _width(word) * height / width
                    if visual_lines > 1 and word.isalpha() and len(word)>1:
                        complete = False
                        break
                    if not .94 <= ratio <= 2.45 or _repeated(frame, cell[2], filled[-1][1]):
                        complete = False
                        break
                if complete:
                    return "skip"
            return "probe"
    # Many wrapped columns on the same row can be read in visual line order.
    if rows == 1 and sum(c[3]>1 for c in filled)>1 and visual_lines > 1:
        return "retry"
    if visual_lines <= rows and coverage >= 1.30:
        return "skip"
    return "retry"


def _repeated(frame, tight, body_box):
    """Avoid counting the start of the description as the leading label."""
    import cv2
    l,t,r,b = tight
    if min(r-l,b-t) < 4 or r-l < (b-t)*1.25:
        return False
    x,y,u,v = body_box
    # Compare only at the leading edge where an omitted label can be masked.
    body = frame[y:min(v,y+4*(b-t)),x:min(u,x+3*(r-l))]
    label = frame[t:b,l:r]
    if b-t>body.shape[0] or r-l>body.shape[1] or label.std()<12:
        return False
    if body.shape[0]*body.shape[1] > 500_000:
        return True
    score = cv2.matchTemplate(body, label, cv2.TM_CCOEFF_NORMED)
    return cv2.minMaxLoc(score)[1] >= .85


def _prefix_covered(frame, raw, filled, texts):
    """Check a short prefix, keeping lookalike labels on the full path."""
    prefix = " ".join(texts).split()
    if not prefix or raw.split()[:len(prefix)] != prefix:
        return False
    return not any(_repeated(frame, cell[2], filled[-1][1]) for cell in filled[:-1])
