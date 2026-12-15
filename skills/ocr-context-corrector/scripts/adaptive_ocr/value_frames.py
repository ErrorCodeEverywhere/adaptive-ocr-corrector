"""Alternate views of the entire field. Keep punctuation close to the edges."""
def variants(frame):
    import cv2
    from .image import _LIMIT
    h, w = frame.shape[:2]
    if (4*w+48)*(4*h+48)>_LIMIT:
        raise ValueError("Use a smaller, tightly cropped value field")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    for scale in (3,4):
        view = cv2.resize(gray, (scale*w,scale*h), interpolation=cv2.INTER_CUBIC)
        if scale==4:
            _, view = cv2.threshold(view,0,255,cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        view = cv2.copyMakeBorder(view,24,24,24,24,cv2.BORDER_CONSTANT,value=255)
        yield cv2.cvtColor(view, cv2.COLOR_GRAY2BGR)
