"""Optional adapter for horizontal PaddleOCR results. No model downloads."""
from math import ceil, floor, isfinite
from .layout import OCRLine, ink_bands, review_layout


def paddle_lines(result):
    """Parse rec_boxes (xyxy), rec_texts and rec_scores from a single result."""
    boxes, texts, scores = (result[k] for k in ("rec_boxes", "rec_texts", "rec_scores"))
    if not len(boxes) == len(texts) == len(scores):
        raise ValueError("Expected aligned boxes, texts and scores")
    lines = []
    for b, text, score in zip(boxes, texts, scores):
        if len(b) != 4 or not all(isfinite(x) for x in b):
            raise ValueError("Expected four finite box coordinates")
        # An empty decoder result is a gap, not a malformed text line.
        if isinstance(text,str) and not text.strip():
            continue
        lines.append(OCRLine(text, (floor(b[0]), floor(b[1]), ceil(b[2]), ceil(b[3])), float(score)))
    return tuple(lines)


def review_paddle(result, image, *, recognizer=None, max_retries=3,
                  protected_boxes=(), dark=False, retry_weak=False):
    """Use a uint8 BGR image in the result's coordinate frame and a local line model."""
    import cv2

    if image.ndim != 3 or image.shape[2] != 3 or str(image.dtype) != "uint8":
        raise ValueError("Expected an 8-bit BGR image")
    height, width = image.shape[:2]
    lines = paddle_lines(result)
    if any(line.box[2] > width or line.box[3] > height for line in lines):
        raise ValueError("OCR boxes exceed image dimensions")
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    bands = ink_bands(gray.tobytes(), width, height, dark=dark)

    read = _reader(gray, recognizer, dark)
    return review_layout(lines, bands=bands, retry=read if recognizer is not None else None,
                         protected_boxes=protected_boxes, max_retries=max_retries, retry_weak=retry_weak)


def _reader(gray, recognizer, dark, *, adaptive=False):
    import cv2
    from .structure import _HAN
    def read(request):
        padding = .25 if adaptive and _HAN.search(request.original) else .13
        # Crop first. Padding is artificial, so adjacent private pixels stay out.
        x, y, right, bottom = request.box
        crop = gray[y:bottom, x:right]
        if dark:
            crop = cv2.bitwise_not(crop)
        h = bottom-y
        scale = min(5., max(1., 32/h))
        scaled = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        pad = max(1, round(padding*scaled.shape[0]))
        crop = cv2.copyMakeBorder(scaled, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
        reading, = recognizer.predict(cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR))
        return reading["rec_text"], float(reading["rec_score"])

    return read


def _runs(mask):
    import numpy as np
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2])]


def _geometry(gray, lines, kind):
    """Look for ruled tables or a clear central gutter between text columns."""
    import numpy as np
    from .layout import _height
    from statistics import median
    h, w = gray.shape
    if len(lines) < 4:
        return kind, ()
    typical = median(_height(x.box) for x in lines)
    if kind in ("table", "auto"):
        rules = (gray < 249)
        vertical = [int((a+b)/2) for a,b in _runs(rules.mean(axis=0) > .77)
                    if b-a <= 3 and typical < a < w-typical]
        horizontal = _runs(rules.mean(axis=1) > .72)
        if (0 < len(vertical) <= 64 and len(horizontal) >= 3
                and all(b-a > .8*typical for a,b in zip(vertical,vertical[1:]))):
            return "table", tuple(vertical)
    if kind in ("auto", "columns"):
        gutters = [(b-a, (a+b)//2) for a,b in _runs(gray.min(axis=0) > 188)
                   if w*.32 <= (a+b)/2 <= w*.68 and b-a >= .56*typical]
        if gutters:
            _, x = max(gutters)
            parts = [[v for v in lines if (v.box[0] >= x) == side] for side in (False, True)]
            if all(len(part) >= 3 and median(len(l.text) for l in part) >= 18
                   and median(l.box[2]-l.box[0] for l in part) >= 7*typical for part in parts):
                return "columns", (x,)
    return kind, ()


def review_paddle_page(result, image, *, kind="auto", dividers=(), recognizer=None,
                       mode="auto", max_retries=None, protected_boxes=(), dark=False,
                       character_width=None, english=True):
    """Inspect a BGR frame without running recognition on an entire table or across columns."""
    return review_lines(paddle_lines(result), image, kind=kind, dividers=dividers,
                        recognizer=recognizer, mode=mode, max_retries=max_retries,
                        protected_boxes=protected_boxes, dark=dark,
                        character_width=character_width, english=english)


def review_lines(lines, image, *, kind="auto", dividers=(), recognizer=None,
                 mode="auto", max_retries=None, protected_boxes=(), dark=False,
                 character_width=None, english=True):
    """Review engine-neutral lines in working-image coordinates."""
    import cv2
    from .structure import review_page
    if image.ndim != 3 or image.shape[2] != 3 or str(image.dtype) != "uint8":
        raise ValueError("Expected an 8-bit BGR image")
    height, width = image.shape[:2]
    if any(x.box[2] > width or x.box[3] > height for x in lines):
        raise ValueError("OCR boxes exceed image dimensions")
    if type(dark) is not bool:
        raise ValueError("dark must be boolean")
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    dividers = tuple(dividers)
    if any(type(x) is not int or not 0 < x < width for x in dividers):
        raise ValueError("Divider outside the image")
    if not dividers and kind in ("auto", "columns", "table"):
        kind, dividers = _geometry(cv2.bitwise_not(gray) if dark else gray, lines, kind)
    bands = () if kind in ("table", "columns") else ink_bands(gray.tobytes(), width, height, dark=dark)
    read = _reader(gray, recognizer, dark, adaptive=True) if recognizer is not None else None
    return review_page(lines, kind=kind, dividers=dividers, bands=bands, retry=read,
                       mode=mode, max_retries=max_retries, protected_boxes=protected_boxes,
                       character_width=character_width, english=english)
