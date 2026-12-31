"""Bounded recognition of an already detected text line using the current PP reader."""
import math


def _predictor(reader):
    engine = reader.engine
    pipeline = getattr(engine, "paddlex_pipeline", None)
    model = getattr(pipeline, "text_rec_model", None)
    if callable(model):
        return model
    return getattr(getattr(reader, "recognizer", None), "predict", None)


def recognize(reader, pixels):
    """Use an existing recognizer, without constructing a reader or fetching a model."""
    if pixels.ndim != 3 or pixels.shape[2] != 3 or not 0 < pixels.shape[0] <= 256:
        return None
    if not 0 < pixels.shape[1] <= min(4096, 48*pixels.shape[0]):
        return None
    engine = reader.engine
    if getattr(engine, "backend", None) == "paddle" and callable(getattr(engine, "paddle_line", None)):
        row = engine.paddle_line(pixels)
    else:
        predict = _predictor(reader)
        if not callable(predict):
            return None
        row, = predict([pixels])
    if row is None:
        return None
    text, score = row["rec_text"], float(row["rec_score"])
    if (not isinstance(text, str) or not 0 < len(text.strip()) <= 160
            or len(text.splitlines()) != 1 or not math.isfinite(score) or not 0 <= score <= 1):
        return None
    return {"rec_text": text.strip(), "rec_score": score}


def crop(frame, box, *, tight, sharpen=False, variant=None):
    """Normalize a line within its detected bounds. Padding never borrows adjacent rows."""
    import cv2
    import numpy as np

    l, t, r, b = box
    if not (0 <= l < r <= frame.shape[1] and 0 <= t < b <= frame.shape[0]):
        return None
    if not (4 <= b-t <= 56 and 8 <= r-l <= 960):
        return None
    gray = cv2.cvtColor(frame[t:b,l:r], cv2.COLOR_BGR2GRAY)
    if np.median(gray) < 128:
        gray = 255-gray
    if tight:
        ys, xs = np.where(gray < 155)
        if len(xs) < 5 or max(ys)-min(ys) < 2:
            return None
        gray = gray[ys.min():ys.max()+1, xs.min():xs.max()+1]
    gray = cv2.resize(gray, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    if variant == "wide":
        gray = cv2.resize(gray, None, fx=1.18, fy=1, interpolation=cv2.INTER_CUBIC)
    elif sharpen:
        gray = cv2.addWeighted(gray, 1.85, cv2.GaussianBlur(gray, (0, 0), 1.8), -.85, 0)
    elif tight or variant == "contrast":
        gray = np.rint(255*(gray.astype(float)/255)**1.65).astype("uint8")
    pad = 7 if tight else 0
    gray = cv2.copyMakeBorder(gray, pad, pad, 5, 5, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def restore_view(frame, profile):
    """Use the bundled stroke filters, without loading a second OCR engine."""
    import cv2
    import numpy as np
    from .stroke_filter import restore

    h, w = frame.shape[:2]
    pixels = frame.astype(np.float32)
    if np.median(pixels) < 128:
        pixels = 255-pixels
    ink = restore(*cv2.split(pixels), profile=profile)
    enlarged = cv2.resize(ink, (4*w, 4*h), interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(enlarged, cv2.COLOR_GRAY2BGR)
