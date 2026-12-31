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
    "text": ("glm-ocr","paddleocr-vl","qwen3-vl","paddle","tesseract","tesseract-js","windows"),
    "table": ("glm-ocr","qwen3-vl","paddleocr-vl","paddle","tesseract","tesseract-js","windows"),
    "value": ("qwen3-vl","paddle","paddleocr-vl","glm-ocr","tesseract","tesseract-js","windows"),
}


def _dark_background(gray):
    """Exact median comparison with a fast path for a clear majority."""
    import numpy as np
    below = 2 * np.count_nonzero(gray < 128)
    if below == gray.size:
        return bool(np.median(gray) < 128)
    # count_nonzero can return a NumPy integer. ink_bands requires a Python bool.
    return bool(below > gray.size)


def _joined_text_height(green, height):
    """Separate small rows bridged by faint descenders from one tall label."""
    import cv2
    import numpy as np
    if not height or height <= 9 or green.size > 65536 or green.shape[1] < 12*height:
        return None
    ink = green < 177
    if not 64 <= ink.sum() < .18*ink.size or green[ink].mean() < 100:
        return None
    counts = ink.sum(axis=1)
    if not _short_cores(counts):
        # An unusually short final line can be much fainter than the first.
        # Check both a sparse tail and a dense bridge between two rows.
        for threshold in (max(4, .04*counts.max()), .25*counts.max()):
            runs = np.flatnonzero(counts >= threshold)
            lengths = [len(x) for x in np.split(runs, np.flatnonzero(np.diff(runs)>1)+1)]
            if max(lengths) <= 8 and sum(n>=3 for n in lengths) >= 2:
                break
        else:
            return None
    # A large capital can have two dense horizontal bars. Require evidence
    # of many separate, short components before changing the height group.
    stats = cv2.connectedComponentsWithStats(ink.astype(np.uint8))[2][1:]
    sizes = stats[stats[:,cv2.CC_STAT_AREA] >= 3, cv2.CC_STAT_HEIGHT]
    if len(sizes) < 16 or np.count_nonzero(sizes > 9) > .1*len(sizes):
        return None
    estimate = float(np.percentile(sizes, 80))
    if 3 <= estimate <= 8 and green.shape[1] >= 24*estimate:
        return estimate
    return None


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
    if not dark and height and height > 9:
        separated = _joined_text_height(frame[:,:,1], height)
        if separated is not None:
            return "text",separated,"joined-lines"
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


def _channel_order(blue, green, red, spread):
    """Return RGB or BGR orientation when channel offsets follow glyph edges."""
    import numpy as np
    # On a subpixel-rendered edge the two outer channels bracket green.
    # A solid text colour alone does not reverse direction across a stroke.
    delta = blue - red
    gradient = (green[:, 2:] - green[:, :-2]) * .5
    edges = (np.abs(gradient) >= 12) & (spread[:, 1:-1] <= 96)
    x = gradient[edges]
    y = delta[:, 1:-1][edges]
    if len(x) < 64 or min(np.count_nonzero(x > 0), np.count_nonzero(x < 0)) < 16:
        return None
    cross = float(np.sum(x*y))
    energy = float(np.sum(x*x))
    # Require a substantial shift and a normalized correlation of at least .5.
    if abs(cross) < .2*energy or cross*cross < .25*energy*float(np.sum(y*y)):
        return None

    return (red, blue) if cross > 0 else (blue, red)


def _subpixel_text(frame, *, restore_detail):
    """Recover horizontal samples only when channel offsets follow glyph edges."""
    import cv2
    import numpy as np

    h, w = frame.shape[:2]
    blue, green, red = cv2.split(frame.astype(np.float32))
    spread = np.maximum.reduce((blue, green, red)) - np.minimum.reduce((blue, green, red))
    order = _channel_order(blue, green, red, spread)
    if order is None:
        return None
    left, right = order
    # The learned filter is bounded to small, light-background crops.
    # Leave larger inputs and dark themes on the original 3x path.
    if restore_detail and h*w <= 65536 and 4*max(w, h)+64 <= 4096 and not _dark_background(green):
        from .stroke_filter import restore
        try:
            return restore(right, green, left)
        except FileNotFoundError:
            # A partial installation may have omitted the optional weights.
            pass
    # Expand the offsets around green. Keep strongly coloured pixels neutral
    # instead of turning a coloured link into a row of vertical stripes.
    samples = np.stack((2*left-green, green, 2*right-green), axis=2)
    coloured = spread > 96
    samples[coloured] = ((blue[coloured]+green[coloured]+red[coloured])/3)[:, None]
    strip = np.clip(samples, 0, 255).astype(np.uint8).reshape(h, 3*w)
    return cv2.resize(strip, (3*w, 3*h), interpolation=cv2.INTER_CUBIC)


def _prefix_preview(reader, frame, height, first):
    """Retry a large uncovered left margin, preserving the original line boxes."""
    import cv2
    from dataclasses import replace

    h, w = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    bands = ink_bands(gray.tobytes(), w, h)
    if len(bands) != len(first.lines) or first.warnings:
        return first
    gaps = []
    for i, (band, line) in enumerate(zip(bands, first.lines)):
        left, top, _, bottom = first.plan.source_box(line.box)
        if bottom <= band[1] or top >= band[3]:
            return first
        if left - band[0] > max(3*height, .12*w) and len(line.text) >= 16:
            gaps.append(i)
    if len(gaps) != 1:
        return first
    i = gaps[0]
    try:
        retry = _windows_small_text(reader, frame, height, restore_detail=False)
    except (OSError, RuntimeError, ValueError):
        return first
    if len(retry.lines) != len(bands) or retry.warnings:
        return first
    other = retry.lines[i]
    left, top, _, bottom = retry.plan.source_box(other.box)
    if (left > bands[i][0]+height or bottom <= bands[i][1] or top >= bands[i][3]
            or not other.text.endswith(" " + first.lines[i].text)):
        return first
    prefix = other.text[:-len(first.lines[i].text)].strip()
    if len(prefix) < 3 or len(prefix) > 64 or re.search(r"[\d±°%=]", prefix):
        return first
    lines = [line.text for line in first.lines]
    lines[i] = other.text
    return replace(first, text="\n".join(lines), review_required=True,
                   warnings=("windows-prefix-preview",))


def _short_cores(counts):
    """Look for short text rows even when the last line has very little ink."""
    import numpy as np
    peak = counts.max()
    for threshold in (.1*peak, max(4, .05*peak)):
        rows = np.flatnonzero(counts >= threshold)
        cores = np.split(rows, np.flatnonzero(np.diff(rows) > 1)+1)
        if any(len(row)>9 for row in cores):
            return False
        if sum(len(row)>=3 for row in cores) >= 2:
            return True
    return False


def _desktop_input(frame, height, *, details=False, review=None):
    """Prepare low-contrast desktop strokes without starting a reader."""
    import cv2
    import numpy as np
    from .stroke_filter import restore

    h, w = frame.shape[:2]
    if h*w > 65536 or w < 8*height or 4*max(h, w)+64 > 4096:
        return None
    blue, green, red = cv2.split(frame.astype(np.float32))
    ink = green < 177
    count = ink.sum()
    if not 64 <= count < .35*ink.size:
        return None
    mean_ink = green[ink].mean()
    if mean_ink < 100:
        return None
    # A pair of faint descenders can join two tiny lines into a tall band.
    # Only override the height if the dense cores are short and separate.
    if height > 9 and not _short_cores(ink.sum(axis=1)):
        return None
    spread = np.maximum.reduce((blue, green, red)) - np.minimum.reduce((blue, green, red))
    if not spread.any():
        # Widen binary-derived strokes to separate adjacent stems.
        if height > 8 or 5*w+64 > 4096:
            return None
        profile, reason, sx = "mono", "windows-monochrome", 5
        # Faint antialiased strokes have few dark cores. The wider binary
        # reconstruction tends to join adjacent letters in these crops.
        if (height <= 7 and mean_ink >= 145
                and np.count_nonzero(green < 95) < .03*count
                and np.count_nonzero(np.bincount(frame[:,:,1][ink])) >= 32):
            try:
                pixels = restore(blue, green, red, profile="faint")
            except FileNotFoundError:
                pass  # Partial install. Keep the previous monochrome path.
            else:
                pixels = np.clip(255 - (255 - pixels.astype(np.float32))*1.1, 0, 255).astype(np.uint8)
                profile, reason, sx = "faint", "windows-faint", 4
    else:
        if ink.mean() > .17 or np.count_nonzero(spread > 96) > .001*spread.size:
            return None
        # Strong changes across adjacent colour channels favour the
        # desktop rasterizer. Smoother edges retain the screen filter.
        edge = (green < 222) & (spread <= 96)
        if not edge.any() or (height <= 8 and np.mean(np.abs(blue[edge]+red[edge]-2*green[edge])) < 10):
            return None
        order = _channel_order(blue, green, red, spread)
        if order is None:
            return None
        red, blue = order
        profile, reason, sx = "desktop", "windows-desktop", 4
    if profile != "faint":
        try:
            if review is not None:
                review()
            pixels = restore(blue, green, red, profile=profile)
        except FileNotFoundError:
            return None
    enlarged = cv2.resize(pixels, (w*sx, h*4), interpolation=cv2.INTER_CUBIC)
    padded = cv2.copyMakeBorder(enlarged, 32, 32, 32, 32, cv2.BORDER_CONSTANT, value=255)
    plan = ImagePlan("enlarge", "enlarge", reason, height, 4, 32, (w, h), horizontal_scale=sx)
    prepared = cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR)
    return (prepared, plan, pixels) if details else (prepared, plan)


def _desktop_text(reader, frame, height):
    from dataclasses import replace
    from concurrent.futures import ThreadPoolExecutor
    from .windows_preview import review_ink
    parallel = (4 <= height <= 7 and frame.shape[0]*frame.shape[1] <= 24000
                and 5*max(frame.shape[:2])+64 <= 4096
                and callable(getattr(reader.engine,"windows_views",None)))
    ink = None
    if parallel:
        # Both filters depend only on the original frame. Keep the same
        # arithmetic and limit concurrency to one additional CPU worker.
        with ThreadPoolExecutor(max_workers=1) as pool:
            def start_review():
                nonlocal ink
                try:
                    ink = pool.submit(review_ink, frame)
                except RuntimeError:
                    # No thread available. Compute the same filter inline.
                    ink = None
            prepared = _desktop_input(frame, height, details=True, review=start_review)
    else:
        prepared = _desktop_input(frame, height, details=True)
    if prepared is None:
        return None
    pixels, plan, restored = prepared
    if (plan.reason in ("windows-monochrome", "windows-desktop")
            and 4 <= height <= 7 and frame.shape[0]*frame.shape[1] <= 24000
            and 5*max(frame.shape[:2])+64 <= 4096
            and callable(getattr(reader.engine, "windows_details", None))):
        from .windows_preview import review_words
        try:
            return review_words(reader.engine, frame, pixels, plan, restored, ink=ink)
        except (KeyError, TypeError, ValueError, OSError, RuntimeError):
            # A missing optional asset or unavailable detailed response should
            # never prevent the usual first pass.
            pass
    return replace(reader.read(pixels, mode="direct"), plan=plan)


def _small_text_input(frame, height, *, restore_detail=True):
    """Return a special working image and its geometry, or defer to ordinary 2x."""
    import cv2
    import numpy as np

    h, w = frame.shape[:2]
    # Do not replace the ordinary 2x pass on a single readable line.
    if height > 8:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if len(ink_bands(gray.tobytes(), w, h, dark=_dark_background(gray))) < 2:
            return None
    subpixel = _subpixel_text(frame, restore_detail=restore_detail and height <= 8)
    scale = 3
    if subpixel is None:
        if height > 8:
            return None
        # Sharpening sparse strokes at the eight-pixel boundary can break them.
        if height == 8:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            ink = gray > 78 if _dark_background(gray) else gray < 177
            if np.count_nonzero(ink) * 8 < ink.size:
                return None
        reason = "windows-small-text"
        large = cv2.resize(frame, (3*w, 3*h), interpolation=cv2.INTER_CUBIC)
        blur = cv2.GaussianBlur(large, (0, 0), 1)
        sharp = cv2.addWeighted(large, 3, blur, -2, 0)
    elif subpixel.shape == (2*h, 2*w):
        reason = "windows-restored"
        scale = 4
        enlarged = cv2.resize(subpixel, (4*w, 4*h), interpolation=cv2.INTER_CUBIC)
        sharp = cv2.cvtColor(enlarged, cv2.COLOR_GRAY2BGR)
    else:
        reason = "windows-subpixel"
        blur = cv2.GaussianBlur(subpixel, (0, 0), 1.25)
        sharp = cv2.cvtColor(cv2.addWeighted(subpixel, 2.5, blur, -1.5, 0), cv2.COLOR_GRAY2BGR)
    padded = cv2.copyMakeBorder(sharp, 32, 32, 32, 32, cv2.BORDER_CONSTANT,
                                value=(255, 255, 255))
    plan = ImagePlan("enlarge", "enlarge", reason, height, scale, 32, (w, h))
    return padded, plan


def _windows_small_text(reader, frame, height, *, restore_detail=True):
    from dataclasses import replace
    prepared = _small_text_input(frame, height, restore_detail=restore_detail)
    if prepared is None:
        return reader.read(frame, mode="enlarge")
    pixels, plan = prepared
    first = replace(reader.read(pixels, mode="direct"), plan=plan)
    if plan.reason == "windows-restored" and first.lines:
        return _prefix_preview(reader, frame, height, first)
    return first


def route_adaptive(frame,names,resolve,kind):
    from .router import RoutedResult, _usable
    if kind not in ("auto","text","table","value"):
        raise ValueError("Unknown adaptive crop type")
    task,height,signal=_classify(frame,kind)
    from .router import _EXISTING
    order=[e for e in (*_ORDER[task], *_EXISTING) if e in names]
    if not order:
        raise ValueError("Configure at least one local reader")
    h,w=frame.shape[:2]
    mode="enlarge" if (2*w+64)*(2*h+64)<=_LIMIT else "direct"
    calls,failures,readings,flags=[],{},{},[]
    selected=None
    direct_evidence=[]
    for key in order:
        calls.append(key)
        try:
            reader=resolve(key)
            if (len(names) == 1 and key in ("paddle", "paddleocr-vl") and
                    kind in ("auto", "text", "table") and isinstance(reader, OCR) and mode != "direct"):
                from .paddle_review import review_crop
                reviewed = review_crop(reader, frame, height, vision=key == "paddleocr-vl",
                                       evidence=direct_evidence)
                if reviewed is not None:
                    return RoutedResult(reviewed.raw, reviewed.text, key, reviewed.text,
                                        "adaptive", task+":"+signal, height, (key,),
                                        {key: reviewed}, (), reviewed.warnings, {},
                                        reviewed.review_required)
            # Two joined text lines can look like one tall compact value.
            # Explicit value requests and actual single lines remain unchanged.
            joined = (signal == "compact-line" and height is not None and height > 9
                      and w >= 16*height and len(names) == 1)
            if (key == "windows" and (task == "text" or joined) and height is not None and height <= 18
                    and isinstance(reader, OCR) and getattr(reader.engine, "backend", None) == "windows"
                    and 3*max(w, h)+64 <= 4096 and (3*w+64)*(3*h+64) <= _LIMIT):
                first = _desktop_text(reader, frame, height)
                if first is not None and joined and not _numeric(first.raw):
                    task, signal = "text", "joined-lines"
                elif first is None or joined:
                    first = (_windows_small_text(reader, frame, height) if height <= 9
                             else reader.read(frame, mode=mode))
            else:
                first=reader.read(frame,mode=mode)
        except (ValueError, RuntimeError, OSError, ImportError) as exc:
            if key=="umi-ocr" and len(names)==1:
                from .external import UmiTimeout
                if isinstance(exc,UmiTimeout):
                    raise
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
        if (len(names) == 1 and selected == "paddle" and isinstance(reader, OCR)
                and kind in ("auto", "text", "table") and mode != "direct"):
            from .paddle_review import fit_preview, preserve_direct
            result = fit_preview(frame, result, height)
            result = preserve_direct(reader, frame, height, direct_evidence, result, enlarged=True)
            if direct_evidence and result.raw == direct_evidence[0].raw:
                first = direct_evidence[0]
        # Use the original line boxes before the table adapter discards them.
        # Never replace an existing correction or the raw reading.
        if (selected=="windows" and task in ("text","table") and isinstance(reader, OCR)
                and result.text==first.raw and getattr(first,"lines",None)):
            from .table_preview import aligned_table_preview
            preview=aligned_table_preview(first.lines,first.raw)
            if preview is not None:
                from dataclasses import replace
                result=replace(result,text=preview,review_required=True,
                               warnings=(*result.warnings,"check-table-order"))
        if warning:
            flags.append(warning)
        readings[selected]=result
    if selected!=order[0]:
        flags.append("fallback-used")
    if failures:
        flags.append("engine-failed")
    plan = getattr(readings[selected], "plan", None)
    if getattr(plan, "reason", None) in ("windows-small-text", "windows-subpixel", "windows-restored",
                                        "windows-desktop", "windows-monochrome", "windows-faint"):
        flags.append("check-small-text")
    if signal=="uncertain-layout":
        flags.append(signal)
    warnings=tuple(dict.fromkeys([*result.warnings,*flags]))
    return RoutedResult(next(iter(readings.values())).raw,result.text,selected,result.text,
                        "adaptive",task+":"+signal,height,tuple(calls),readings,(),warnings,
                        failures,bool(warnings or result.review_required))
