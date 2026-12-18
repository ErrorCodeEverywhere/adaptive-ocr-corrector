"""Opt-in routing for one cropped passage, table or value. No reference text or paths."""
import re
from statistics import median

from .image import _LIMIT, ImagePlan, OCR
from .layout import ink_bands
from .table import _grid, _spaced_row, _recover
from .values import read_value


# These are preferences, not a model inventory. Only caller-supplied readers
# participate. Explicit layout requests are handled in the original router.
_ORDER = {
    "text": ("glm-ocr","paddleocr-vl","qwen3-vl","paddle","tesseract-js","windows"),
    "table": ("glm-ocr","qwen3-vl","paddleocr-vl","paddle","tesseract-js","windows"),
    "value": ("qwen3-vl","paddle","paddleocr-vl","glm-ocr","tesseract-js","windows"),
}


def _dark_background(gray):
    """Exact median comparison with a fast path for a clear majority."""
    import numpy as np
    below = 2 * np.count_nonzero(gray < 128)
    if below == gray.size:
        return bool(np.median(gray) < 128)
    # count_nonzero can return a NumPy integer. ink_bands requires a Python bool.
    return bool(below > gray.size)


def _classify(frame,kind):
    """Classify the crop before loading a model. Compact text is provisional."""
    import cv2
    import numpy as np
    h,w=frame.shape[:2]
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    dark=_dark_background(gray)
    bands=ink_bands(gray.tobytes(),w,h,dark=dark)
    height=float(median(y1-y0 for _,y0,_,y1 in bands)) if bands else None
    if kind!="auto":
        return kind,height,"explicit"
    if not dark and (_grid(frame) or _spaced_row(frame)):
        return "table",height,"column-geometry"
    if bands and 2 <= len(bands) <= 5 and w >= 12*height:
        # Wide vertical whitespace inside the text can signal columns whose
        # wrapping exceeds the supported grid. Keep the no-grid warning.
        ink = gray>78 if dark else gray<177
        occupied = np.flatnonzero(ink.any(axis=0))
        if np.count_nonzero(np.diff(occupied)>max(6,1.5*height)) >= 2:
            return "table",height,"weak-columns"
    if bands and len(bands)<=2:
        left=min(b[0] for b in bands)
        right=max(b[2] for b in bands)
        # A superscript can split the foreground of a single value into two bands.
        if bands[-1][3]-bands[0][1] <= 1.6*height and right-left<=20*height:
            mask=gray[:,left:right]
            foreground=mask>78 if dark else mask<177
            spaces=np.flatnonzero(foreground.any(axis=0))
            if len(spaces) and not np.any(np.diff(spaces)>max(5,1.6*height)):
                return "value",height,"compact-line"
    return "text",height,"text-layout" if bands else "uncertain-layout"


def _numeric(text):
    text=text.strip()
    return bool(len(text)<=96 and len(text.split())<=8 and re.match(r"[<>≤≥≈=±+\-−$£€¥.,\s]*[0-9]",text))


def _review(reader,frame,first,task,mode):
    if mode=="direct":
        return first,"size-limit"
    if task=="table":
        return _recover(frame,first,reader.read,16,smart=True),None
    if task=="value":
        h,w=frame.shape[:2]
        if (4*w+48)*(4*h+48)>_LIMIT:
            return first,"value-size-limit"

        class CachedFirst:
            def read(self,image,*,mode):
                if mode=="enlarge":
                    return first
                return reader.read(image,mode=mode)
        return read_value(CachedFirst(),frame),None
    return first,None


def _windows_small_text(reader, frame, height):
    """Sharpen enlarged strokes once, keeping boxes in working pixels."""
    import cv2
    import numpy as np
    from dataclasses import replace

    h, w = frame.shape[:2]
    # At the eight-pixel boundary, sharpening sparse text can break fine
    # strokes. Keep the ordinary pass unless ink covers at least 1/8.
    if height == 8:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        ink = gray > 78 if _dark_background(gray) else gray < 177
        if np.count_nonzero(ink) * 8 < ink.size:
            return reader.read(frame, mode="enlarge")
    large = cv2.resize(frame, (3*w, 3*h), interpolation=cv2.INTER_CUBIC)
    blur = cv2.GaussianBlur(large, (0, 0), 1)
    sharp = cv2.addWeighted(large, 3, blur, -2, 0)
    padded = cv2.copyMakeBorder(sharp, 32, 32, 32, 32, cv2.BORDER_CONSTANT,
                                value=(255, 255, 255))
    result = reader.read(padded, mode="direct")
    plan = ImagePlan("enlarge", "enlarge", "windows-small-text", height, 3, 32, (w, h))
    return replace(result, plan=plan)


def route_adaptive(frame,names,resolve,kind):
    from .router import RoutedResult, _usable
    if kind not in ("auto","text","table","value"):
        raise ValueError("Unknown adaptive crop type")
    task,height,signal=_classify(frame,kind)
    order=[e for e in _ORDER[task] if e in names]
    if not order:
        raise ValueError("Configure at least one local reader")
    h,w=frame.shape[:2]
    mode="enlarge" if (2*w+64)*(2*h+64)<=_LIMIT else "direct"
    calls,failures,readings,flags=[],{},{},[]
    selected=None
    for key in order:
        calls.append(key)
        try:
            reader=resolve(key)
            # Only the built-in Windows text reader needs this preparation.
            # Keep oversized frames, tables and value retries on the usual path.
            if (key == "windows" and task == "text" and height is not None and height <= 8
                    and isinstance(reader, OCR) and getattr(reader.engine, "backend", None) == "windows"
                    and 3*max(w, h)+64 <= 4096 and (3*w+64)*(3*h+64) <= _LIMIT):
                first = _windows_small_text(reader, frame, height)
            else:
                first=reader.read(frame,mode=mode)
        except (ValueError, RuntimeError, OSError, ImportError) as exc:
            failures[key]=type(exc).__name__
            continue
        readings[key]=first
        if _usable(first):
            selected=key
            break
        flags.append("unusable-"+key)
    if not readings:
        raise RuntimeError("All configured OCR engines failed: "+", ".join(failures))
    if not selected:
        selected=next(iter(readings))
        result=readings[selected]
        # Some line readers return no text on a whole grid even though the
        # individual cells are legible. Do not lose that recovery path when
        # no alternate reader succeeded. Numeric retries preserve raw values.
        if (task in ("table", "value") and not result.raw.strip()
                and getattr(result, "finish_reason", "stop") == "stop"):
            result,warning=_review(resolve(selected),frame,result,task,mode)
            readings[selected]=result
            if warning:
                flags.append(warning)
        if getattr(result,"decision",None)!="recovered":
            flags.append("no-complete-reading")
        else:
            flags.append("first-pass-incomplete")
    else:
        if kind=="auto" and task=="value" and not _numeric(first.raw):
            task,signal="text","compact-label"
        result,warning=_review(reader,frame,first,task,mode)
        if warning:
            flags.append(warning)
        readings[selected]=result
    if selected!=order[0]:
        flags.append("fallback-used")
    if failures:
        flags.append("engine-failed")
    if getattr(getattr(readings[selected], "plan", None), "reason", None) == "windows-small-text":
        flags.append("check-small-text")
    if signal=="uncertain-layout":
        flags.append(signal)
    warnings=tuple(dict.fromkeys([*result.warnings,*flags]))
    return RoutedResult(next(iter(readings.values())).raw,result.text,selected,result.text,
                        "adaptive",task+":"+signal,height,tuple(calls),readings,(),warnings,
                        failures,bool(warnings or result.review_required))
