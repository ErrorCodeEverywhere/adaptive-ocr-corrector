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

    def read(request):
        # Crop first. Padding is artificial, so adjacent private pixels stay out.
        x, y, right, bottom = request.box
        crop = gray[y:bottom, x:right]
        if dark:
            crop = cv2.bitwise_not(crop)
        h = bottom-y
        scale = min(5., max(1., 32/h))
        scaled = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        pad = max(1, round(.13*scaled.shape[0]))
        crop = cv2.copyMakeBorder(scaled, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
        reading, = recognizer.predict(cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR))
        return reading["rec_text"], float(reading["rec_score"])

    return review_layout(lines, bands=bands, retry=read if recognizer is not None else None,
                         protected_boxes=protected_boxes, max_retries=max_retries, retry_weak=retry_weak)
