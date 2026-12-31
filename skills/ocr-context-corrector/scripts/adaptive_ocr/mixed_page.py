"""Read small English documents in visual regions before per-crop OCR."""
from dataclasses import dataclass
import re
from typing import Optional

from .image import _frame, _LIMIT
from .external import UmiTimeout
from .router import RoutedResult
from .table_preview import page_preview
from .quotation import quote_preview


@dataclass(frozen=True)
class PageRegion:
    box: tuple
    separator: str
    result: Optional[RoutedResult]
    error: Optional[str] = None


@dataclass(frozen=True)
class MixedPage:
    size: tuple
    regions: tuple
    raw: str
    text: str
    warnings: tuple
    review_required: bool
    decision: str = "regions"
    first_pass: Optional[RoutedResult] = None


def _runs(projection, gap):
    """Merge adjacent ink runs separated by less than gap pixels."""
    import numpy as np
    positions = np.flatnonzero(projection)
    if not len(positions):
        return []
    ends = np.flatnonzero(np.diff(positions) > gap)
    if len(ends)>1024:
        return [(int(positions[0]),int(positions[-1])+1)]
    return [(int(part[0]),int(part[-1])+1) for part in np.split(positions, ends+1)]


def _letter_height(mask):
    """Use connected components, ignoring rules and isolated dust."""
    import cv2
    import numpy as np
    h,w=mask.shape
    factor=min(1.0, 1400/max(h,w))
    sample=mask.astype("uint8")
    if factor<1:
        sample=cv2.resize(sample,(max(1,round(w*factor)),max(1,round(h*factor))),
                          interpolation=cv2.INTER_NEAREST)
    stats=cv2.connectedComponentsWithStats(sample,connectivity=8)[2][1:]
    widths,heights,areas=stats[:,2],stats[:,3],stats[:,4]
    valid=(heights>=4)&(heights<=96)&(widths<=heights*2)&(areas>=6)
    return max(4,min(100,round(float(np.median(heights[valid]))/factor))) if valid.any() else 10


def _body_columns(mask, em):
    """Find a gutter that starts below a single spanning heading.

    Return the heading cut and the column cut together. Splitting all row
    gaps first would interleave the last line of one column with the other.
    """
    import numpy as np
    rows = _runs(mask.any(axis=1), max(2, em // 4))
    if len(rows) < 3:
        return None
    (_, bottom), (start, _) = rows[:2]
    if start - bottom < max(4, em) or bottom - rows[0][0] > 4 * em:
        return None
    body = mask[start:]
    xs = np.flatnonzero(body.any(axis=0))
    width = int(xs[-1] - xs[0] + 1)
    # Reject a pair of words, a single indented paragraph and a thin margin.
    strips = _runs(body.any(axis=0), max(5, round(1.1 * em), round(.02 * width)))
    if len(strips) != 2 or min(b-a for a, b in strips) < .26 * width:
        return None
    (_, left), (right, _) = strips
    cut = (left + right) // 2
    if not mask[:bottom, left:right].any():
        return None  # No spanning title. The normal column detector can decide.
    bands = [_runs(side.any(axis=1), max(2, em // 4))
             for side in (body[:, :cut], body[:, cut:])]
    if (min(map(len, bands)) < 3 or abs(bands[0][0][0] - bands[1][0][0]) > em
            or min(lines[-1][1] for lines in bands) < 5 * em):
        return None
    return (bottom + start) // 2, cut, right - left < max(1.85 * em, .055 * width)


def _parts(frame, limit, *, signals=None, check_nested_gutters=False):
    import cv2
    import numpy as np
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    h,w=gray.shape
    from .adaptive import _dark_background
    dark=_dark_background(gray)
    mask=gray>82 if dark else gray<218
    if not mask.any():
        return [],("no-visible-ink",)
    if signals is not None:
        # A horizontal break needs at least four blank rows. Even a
        # narrow column cut needs six pixels between ink coordinates.
        # If neither cut is possible, skip component analysis entirely.
        ys = np.flatnonzero(mask.any(axis=1))
        xs = np.flatnonzero(mask.any(axis=0))
        if not (np.diff(ys) >= 5).any() and not (np.diff(xs) >= 6).any():
            return [((0,0,w,h),"")], ("single-region",)
    em=_letter_height(mask)
    blocks=[]
    warnings=[]
    ygap=max(5,round(1.35*em))
    xgap=max(8,round(1.85*em))

    def emit(l,t,r,b,sep):
        region=mask[t:b,l:r]
        xs=np.flatnonzero(region.any(axis=0))
        ys=np.flatnonzero(region.any(axis=1))
        if not len(xs) or not len(ys):
            return
        # Source coordinates, with a narrow halo that never crosses a cut.
        pad=max(1,min(3,round(em*.15)))
        x0=max(l,l+int(xs[0])-pad)
        y0=max(t,t+int(ys[0])-pad)
        x1=min(r,l+int(xs[-1])+1+pad)
        y1=min(b,t+int(ys[-1])+1+pad)
        blocks.append(((x0,y0,x1,y1),sep))

    def walk(l,t,r,b,sep,depth):
        if len(blocks)>limit:
            return
        local=mask[t:b,l:r]
        yy=_runs(local.any(axis=1),ygap)
        if not yy:
            return
        xx=_runs(local.any(axis=0),xgap)
        height=yy[-1][1]-yy[0][0]
        width=xx[-1][1]-xx[0][0]
        # Separate true side-by-side columns before following paragraph gaps.
        # A full-width heading that bridges the gutter is peeled off first.
        wide=_runs(local.any(axis=0),max(xgap,round(.055*width)))
        # Some documents use a gutter closer to one glyph height. Require
        # two broad, tall strips to avoid treating adjacent words as columns.
        narrow=False
        if signals is not None and depth<5 and len(wide)==1 and height>=9*em:
            pair=_runs(local.any(axis=0),max(6,round(1.25*em),round(.025*width)))
            if len(pair)==2 and min(v-u for u,v in pair)>.30*width:
                wide=pair
                narrow=True
        if depth<5 and len(wide)==2 and height>5*em and min(v-u for u,v in wide)>.24*width:
            cuts=[0,(wide[0][1]+wide[1][0])//2,r-l]
            strips=[local[:,x:u] for x,u in zip(cuts,cuts[1:])]
            occupied=[np.flatnonzero(s.any(axis=1)) for s in strips]
            overlap=min(a[-1] for a in occupied)-max(a[0] for a in occupied)
            # In a tiny column, two aligned word spaces can look like a
            # second gutter. A separate caption can inflate the block height.
            supported = True
            if check_nested_gutters and narrow and depth and em < 9:
                shared = strips[0].any(axis=1) & strips[1].any(axis=1)
                supported = len(_runs(shared, 2)) >= 3
            if supported and overlap>=3*em and any(sum(s.any(axis=1))>3*em for s in strips):
                if signals is not None:
                    signals.add("narrow-columns" if narrow else "parallel-columns")
                for i,(x,u) in enumerate(zip(cuts,cuts[1:])):
                    walk(l+x,t,l+u,b,sep if not i else "\n\n",depth+1)
                return
        if depth<5 and len(yy)>1:
            cuts=[0]+[(a[1]+z[0])//2 for a,z in zip(yy,yy[1:])]+[b-t]
            for i,(y,v) in enumerate(zip(cuts,cuts[1:])):
                walk(l,t+y,r,t+v,sep if not i else "\n\n",depth+1)
                if len(blocks)>limit:
                    return
            return
        # A wrapped first label with shorter adjacent cells is easy to
        # interleave. Only split when the other cells start on the same line.
        if 2<=len(xx)<=6 and height>=2*em and depth<5:
            lines=[_runs(local[:,x:u].any(axis=1),max(2,em//6)) for x,u in xx]
            starts=[v[0][0] for v in lines]
            if (max(starts)-min(starts)<=em and any(len(v)>1 for v in lines[:-1])
                    and any(len(v)==1 for v in lines)):
                cuts=[0]+[(a[1]+z[0])//2 for a,z in zip(xx,xx[1:])]+[r-l]
                for i,(x,u) in enumerate(zip(cuts,cuts[1:])):
                    emit(l+x,t,l+u,b,sep if not i else "\t")
                warnings.append("inferred-cell-order")
                return
        emit(l,t,r,b,sep)

    heading = _body_columns(mask, em) if signals is not None else None
    if heading:
        top, cut, narrow = heading
        signals.add("narrow-columns" if narrow else "parallel-columns")
        emit(0, 0, w, top, "")
        walk(0, top, cut, h, "\n\n", 1)
        walk(cut, top, w, h, "\n\n", 1)
    else:
        walk(0,0,w,h,"",0)
    if len(blocks)>limit:
        return [((0,0,w,h),"")],("region-budget",)
    if len(blocks)==1:
        return [((0,0,w,h),"")],("single-region",)
    return blocks,tuple(dict.fromkeys(warnings))


def _unclosed_single_quote(text):
    # Ignore contractions and trailing possessives. Only an unmatched
    # opening mark is actionable for straight single quotes.
    if "'" not in text:
        return False
    starts = re.findall(r"(?<![\w)\]])'(?=[a-z])(?!tis\b|twas\b|til\b|cause\b|em\b)", text, re.I)
    ends = re.findall(r"(?<=\S)'(?!\w)", text)
    return len(starts) > len(ends)


def _missing_underscore(ink, text, height):
    """Look for low horizontal strokes that the reading cannot account for."""
    import cv2
    stats = cv2.connectedComponentsWithStats(ink.astype("uint8"))[2][1:]
    widths, heights, areas = stats[:, 2], stats[:, 3], stats[:, 4]
    strokes = stats[(widths >= .4 * height) & (widths <= 1.8 * height)
                    & (widths >= 4 * heights) & (areas >= .8 * widths * heights)]
    if not len(strokes) or len(strokes) > 256:
        return False

    # Reject detached letter bases with ink directly above them, and
    # midline dashes with neighbouring letters continuing below them.
    h = round(height)
    count = pairs = 0
    for x, y, w, t, _ in strokes:
        if ink[max(0, y-h):y, x:x+w].any():
            continue
        side = ink[:, max(0, x-2*h):x+w+2*h]
        above = side[max(0, y-h):y].sum()
        below = side[y+t:y+t+max(2, h//3)].sum()
        if above >= h and below * 8 < above:
            count += 1
            # Adjacent underscores can merge into one long stroke.
            if w > height:
                pairs += 1
    return count + pairs > text.count("_") or pairs > text.count("__")


def _raised_quotes(row, words):
    """Look for raised quotes read as I or l at both ends of a word."""
    h = len(row)
    spans = _runs(row.any(axis=0), max(3, round(h / 4)))
    if len(spans) != len(words):
        return False
    for word, (left, right) in zip(words, spans):
        if not re.fullmatch(r"[Il][a-zA-Z]+[Il][.,;:!?]?", word):
            continue
        token = row[:, left:right]
        parts = _runs(token.any(axis=0), 1)
        if len(parts) < 3:
            continue
        # A trailing comma or period may occupy its own component.
        raised = [i for i, (x, end) in enumerate(parts)
                  if end-x <= h/4 and not token[h//2:, x:end].any()]
        last = len(parts) - 1
        if word[-1] in ".,;:!?" and last not in raised:
            last -= 1
        if last >= 2 and 0 in raised and last in raised:
            return True
    return False


def _extra_word(ink, bands, lines):
    """Require at least two matching rows before flagging one extra ink group."""
    import numpy as np

    if len(lines) != len(bands) or not 3 <= len(lines) <= 64:
        return False
    extra = False
    for (_, top, _, bottom), line in zip(bands, lines):
        h = bottom-top
        xs = np.flatnonzero(ink[top:bottom].any(axis=0))
        gaps = np.diff(xs) - 1
        threshold = max(3, round(h / 5))
        # Reject spacing where lowering the threshold one pixel splits a word.
        if (gaps == threshold - 1).any():
            return False
        cuts = np.flatnonzero(gaps >= threshold)
        difference = len(cuts) + 1 - len(line.split())
        if not difference:
            continue
        # A detached punctuation mark or a split letter is not a word.
        if extra or difference != 1:
            return False
        if any(span[-1] - span[0] + 1 < h/2 for span in np.split(xs, cuts+1)):
            return False
        extra = True
    return extra


def _block_warning(frame, text, height):
    """Review otherwise ordinary single blocks without another OCR call."""
    import cv2
    from .adaptive import _dark_background
    from .layout import ink_bands

    if height is None or height < 9:
        return "check-small-text"
    if text.count('"') % 2 or text.count("“") != text.count("”"):
        return "check-quote-pair"
    text_warning = None
    if _unclosed_single_quote(text):
        text_warning = "check-quote-pair"
    elif re.search(r"\b(?:l/[A-Z]|[A-Z]/l)\b", text):
        text_warning = "check-lookalike"
    # Bound component analysis and avoid resampling one-pixel strokes.
    if frame.shape[0] * frame.shape[1] > 1_000_000:
        return text_warning
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    dark = _dark_background(gray)
    ink = gray > 78 if dark else gray < 177
    if _missing_underscore(ink, text, height):
        return "check-underscore"
    if text_warning:
        return text_warning
    lines = text.splitlines()
    suspect_quotes = re.search(r"\b[Il][a-zA-Z]+[Il]\b", text)
    if len(lines) == 1 and not suspect_quotes:
        return None
    bands = ink_bands(gray.tobytes(), gray.shape[1], gray.shape[0], dark=dark)
    if len(lines) > len(bands) and re.search(r"\b([b-hj-z]) *\r?\n *\1[a-z]{2,}\b", text):
        return "check-line-fragment"
    if suspect_quotes and len(lines) == len(bands):
        for (_, top, _, bottom), line in zip(bands, lines):
            if _raised_quotes(ink[top:bottom], line.split()):
                return "check-quote-pair"
    if _extra_word(ink, bands, lines):
        return "check-word-coverage"
    return None


def _plain_block(result):
    """Do not promote an ordinary one-block layout into a content warning."""
    text = result.text
    return (result.reason.startswith("text:") and not result.review_required
            and not result.warnings and not result.failures and not _incomplete(result)
            and len(text.split()) >= 4
            and not re.search(r"[\d\t<>\\|{}=\ufffd]|[−±×µ°≤≥]", text)
            and all(text.count(a) == text.count(b) for a, b in (("(", ")"), ("[", "]"))))


def _trim_preview(text, flags):
    # Leading and trailing tabs in a rectangular preview represent empty cells.
    return text if "html-table-preview" in flags or "check-table-order" in flags else text.strip()


def _incomplete(result):
    # Repeated words can be legitimate in tables. A repetition advisory alone
    # should not force a second reading or discard an otherwise useful result.
    return (not result.text.strip() or
            any(w in result.warnings for w in ("output-truncated", "unexpected-stop")))


def _blank_caption(router, crop, result):
    """Retry only an empty compact region, keeping all original value evidence."""
    from .image import OCR

    if (router._names != {"windows"} or result.reason != "value:compact-line"
            or result.raw.strip() or result.text.strip()
            or result.ink_height is None or result.ink_height > 8):
        return None
    reader = router._readers.get("windows")
    if not isinstance(reader, OCR) or getattr(reader.engine, "backend", None) != "windows":
        return None
    value = result.readings["windows"]
    if any(re.search(r"[\d%±°]", text) for text in getattr(value, "readings", ())):
        return None
    try:
        retry = router.read(crop, kind="text", strategy="adaptive")
    except (RuntimeError, ValueError, OSError, ImportError):
        return None
    candidate = retry.text.strip()
    if (getattr(retry.readings["windows"].plan, "reason", None) == "windows-restored"
            and re.fullmatch(r"[A-Za-z]{3,24}(?: [A-Za-z]{1,24}){0,3}", candidate)):
        return candidate
    return None


def read_page(router,source,*,max_regions=16,protected_boxes=(),smart=False):
    """Read a page in order, retaining partial failures and all original boxes."""
    if router._closed:
        raise RuntimeError("Router already closed")
    if type(smart) is not bool:
        raise ValueError("smart must be a boolean")
    if type(max_regions) is not int or not 1<=max_regions<=64:
        raise ValueError("Use a region limit between 1 and 64")
    if tuple(protected_boxes):
        raise ValueError("Redact sensitive information before page recognition")
    frame=_frame(source)
    h,w=frame.shape[:2]
    signals=set()
    boxes,notes=_parts(frame,max_regions,signals=signals if smart else None,
                       check_nested_gutters=smart and router._names == {"windows"})
    warnings=list(notes)
    decision="regions"
    first_pass=None
    if not boxes:
        decision="empty"
    elif len(boxes)==1:
        decision="region-budget" if "region-budget" in notes else "single"
    elif smart:
        if "parallel-columns" in signals:
            decision="split-columns"
        elif "narrow-columns" in signals:
            decision="split-narrow"
        elif (2*w+64)*(2*h+64)>_LIMIT:
            decision="split-large"
        else:
            # Reuse this single pass directly. Do not run all the crops merely
            # to compare them with a complete page. Mark unresolved order cues.
            try:
                first_pass=router.read(frame,strategy="adaptive")
            except UmiTimeout:
                raise
            except (RuntimeError, OSError, ImportError):
                warnings.append("whole-failed")
                decision="split-fallback"
            else:
                if not _incomplete(first_pass):
                    if first_pass.review_required:
                        warnings.append("check-region")
                    region=PageRegion((0,0,w,h),"",first_pass)
                    preview, flags = page_preview(frame, first_pass.text)
                    warnings.extend(w for w in first_pass.warnings
                                    if w in ("check-paddle-views", "paddle-retry-failed", "check-paddle-spacing"))
                    if "check-table-order" in first_pass.warnings:
                        flags+=("check-table-order",)
                    warnings.extend(flags)
                    return MixedPage((w,h),(region,),first_pass.raw.strip(),_trim_preview(preview, flags),
                                     tuple(dict.fromkeys(warnings)),bool(warnings),"whole")
                warnings.append("whole-incomplete")
                decision="split-fallback"
    regions=[]
    raw=[];text=[]
    for box,separator in boxes:
        x,y,u,v=box
        try:
            result=router.read(frame[y:v,x:u].copy(),strategy="adaptive")
        except UmiTimeout:
            raise
        except (RuntimeError, OSError, ImportError) as exc:
            regions.append(PageRegion(box,separator,None,type(exc).__name__))
            warnings.append("region-failed")
            continue
        regions.append(PageRegion(box,separator,result))
        raw.append(separator+result.raw.strip())
        preview = result.text
        flags = ()
        if smart:
            crop = frame[y:v,x:u]
            if "check-small-text" in result.warnings:
                warnings.append("check-small-text")
            if "windows-word-preview" in result.warnings:
                warnings.append("windows-word-preview")
            preview, flags = page_preview(crop, preview)
            warnings.extend(w for w in result.warnings
                            if w in ("check-paddle-views", "paddle-retry-failed", "check-paddle-spacing"))
            if "check-table-order" in result.warnings:
                flags+=("check-table-order",)
            if not preview and decision in ("split-columns", "split-narrow"):
                caption = _blank_caption(router, crop, result)
                if caption:
                    preview = caption
                    flags = ("windows-label-preview", "check-small-text")
            if (not flags and decision in ("split-columns", "split-narrow")
                    and result.reason.startswith("text:") and not result.review_required):
                preview, flags = quote_preview(crop, preview, result.ink_height)
            warnings.extend(flags)
        if smart and decision == "single" and not flags and _plain_block(result):
            warning = _block_warning(crop, preview, result.ink_height)
            if warning:
                warnings.append(warning)
            else:
                warnings.remove("single-region")
        text.append(separator+_trim_preview(preview, flags))
        if result.review_required:
            warnings.append("check-region")
    if boxes and not any(r.result is not None for r in regions):
        if first_pass is None:
            raise RuntimeError("No page region could be read")
        return MixedPage((w,h),tuple(regions),first_pass.raw.strip(),first_pass.text.strip(),
                         tuple(dict.fromkeys(warnings)),True,"failed-regions",first_pass)
    joined = "".join(text)
    preview = _trim_preview(joined.strip(" \r\n"), warnings)
    return MixedPage((w,h),tuple(regions),"".join(raw).strip(),preview,
                     tuple(dict.fromkeys(warnings)),bool(warnings),decision,first_pass)
