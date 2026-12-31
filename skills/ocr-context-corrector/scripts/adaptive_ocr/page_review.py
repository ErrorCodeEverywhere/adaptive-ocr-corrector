"""Shared page checks for the Windows wizard, Python library and Skill."""
import re

from .windows_preview import _known

# Mixed codes, punctuation inside a value, prices and measured quantities.
_VALUE = re.compile(
    r"(?i)(?:\b[a-z]+[-_]?\d|\d[-_]?[a-z]|\d[.,:/]\d|[$£€¥]\s*\d|"
    r"\d\s*(?:%|°|mg\b|kg\b|mm\b|ml\b|hz\b|kw\b|v\b|ma\b)|"
    r"\b(?:port|ref|id|invoice|sample|serial)\s*[:#-]?\s*\d|[Øø]\d|\d[:.][Øø])")
_WORD = re.compile(r"\b[A-Za-z]{4,40}\b")
_NOISE = re.compile(r"[a-z][^\x00-\x7f][a-z]|[a-z][A-Z][a-z]|[a-z][„•]|[„•][a-z]",re.ASCII)


def _better_word(left, right):
    # Preserve case, real words, identifiers, punctuation and user-specific names.
    if not left.islower() or not right.islower() or not (4 <= len(left) <= 32):
        return False
    if _known(left) or not _known(right):
        return False
    from difflib import SequenceMatcher
    return SequenceMatcher(None, left, right, autojunk=False).ratio() >= .75


# Agreement is useful for routine values, but similar glyphs can fool
# the reader at both scales. Always mark these for manual verification.
_AMBIGUOUS = re.compile(
    r"\b[A-Z]*[OI][A-Z]*[-_]?\d|\b\d+[SOIl]\b|\b[A-Z]{1,4}\d+[A-Z]?\b|[Øø][\d.]|[\d.:][Øø]")
_TOKEN = re.compile(r"([^\W\d_]+)([.,!?;:\-]?)",re.UNICODE)


def _reconcile(text, other):
    """Use observed spelling only. Do not reconstruct missing words or reorder lines."""
    left, right = text.split(), other.split()
    if len(left)!=len(right) or len(left)>160:
        return text
    edits=[]
    for i,(m,candidate) in enumerate(zip(re.finditer(r"\S+",text),right)):
        word=m.group()
        if word==candidate:
            continue
        a,b=(_TOKEN.fullmatch(w) for w in (word,candidate))
        if not a or not b or not candidate.isascii():
            continue
        # If zoom kept a fragment and repeated it in the next word,
        # accepting the replacement would introduce a second prefix.
        if i and left[i-1]+a[1]==b[1]:
            continue
        # Restrict punctuation repair to sentence endings, never ID suffixes.
        end = text[m.end():].lstrip(" \t")
        stop = (a[2] in ("","-") and b[2]=="." and len(a[1])>=3 and a[1].islower()
                and _known(b[1]) and (not end or end[0] in "\r\n"))
        if a[2]!=b[2] and not stop:
            continue
        if (stop and a[1]==b[1]) or _better_word(a[1],b[1]):
            edits.append((m.start(),m.end(),candidate))
    for start,end,word in reversed(edits):
        text=text[:start]+word+text[end:]
    return text


def _suspect(text):
    return _NOISE.search(text) or any(not _known(w) and w.islower() for w in _WORD.findall(text))


def assess(text, other=None):
    """Use the same risk policy for the single preview and exported batch."""
    flags = []
    differs = bool(other and text.split()!=other.split())
    if _AMBIGUOUS.search(text) or (_VALUE.search(text) and (not other or differs)):
        flags.append("verify-values")
    if _suspect(text):
        flags.append("verify-spelling")
    if differs:
        revised=_reconcile(text,other)
        if revised!=text:
            flags.append("spelling-preview")
            text=revised
        # A secondary read that only introduces misspellings should not
        # make clean, correctly punctuated text look suspect.
        if (flags or not _suspect(other) or
                re.findall(r"\d+",text)!=re.findall(r"\d+",other)):
            flags.append("verify-views")
    return text, tuple(flags)


def second_view(reader, frame, page, *, word_boxes=None):
    """One bounded retry for a single, short English block. Skip tiny,
    already restored text, tables, mixed layouts and expensive full pages."""
    if page.decision not in ("single","whole") or len(page.regions)!=1:
        return None
    region=page.regions[0].result
    if not region or not region.reason.startswith("text:") or not region.ink_height:
        return None
    h,w=frame.shape[:2]
    if (not 7 <= region.ink_height <= 16 or h*w>160000 or max(h,w)*3>4096
            or "windows-word-preview" in page.warnings or len(page.text.split())<4
            or not re.search(r"[A-Za-z]{3}",page.text)):
        return None
    # Skip larger, clean prose unless the last sentence looks truncated
    # or a line begins with an unfamiliar capitalised word.
    if region.ink_height>11 and not page.review_required:
        incomplete = bool(re.search(r"[.!?]\s+[A-Z].*[a-z]$",page.text,re.S))
        uncertain = any(not _known(w) for w in re.findall(r"(?m)^[A-Z][a-z]{3,39}\b",page.text))
        if not (incomplete or uncertain or _VALUE.search(page.text) or _suspect(page.text)):
            return None
    import cv2
    try:
        larger=cv2.resize(frame,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
        if word_boxes is not None and callable(getattr(reader.engine,"windows_details",None)):
            lines,words=reader.engine.windows_details(larger)
            word_boxes.extend(words)
        else:
            lines=reader.engine.read_lines(larger)
        return "\n".join(line.text for line in lines)
    except (OSError,RuntimeError,ValueError,cv2.error):
        return None


# A space between letters and digits may itself be an OCR error,
# even when independent scales place the same gap there.
_HIGH_RISK = re.compile(
    r"\b[A-Z]{1,6}[ \t]+(?:[-_/][ \t]*)?\d|\b\d+[ \t]+[A-Z]{2,6}\b|"
    r"\b[A-Z]*[OI][A-Z]*[-_]?\d|\b\d+[SOIl]\b|[Øø]|[$£€¥%]|"
    r"(?i:\b(?:id|serial|ref|invoice|port|account)\b)|[+\-−±=]\s*\d")


def _complete_match(page, other):
    text=page["text"]
    return (page["raw"]==text==other and len(text.split())>=7 and text.isascii()
            and text.rstrip().endswith((".","!","?")) and "\t" not in text)


def _confirm_code(reader,frame,text,views=None):
    """A compact label requires a third, independent scale, not a majority vote."""
    if reader is None or frame is None or max(frame.shape[:2])*4>4096:
        return False
    import cv2
    try:
        larger=cv2.resize(frame,None,fx=4,fy=4,interpolation=cv2.INTER_CUBIC)
        check="\n".join(line.text for line in reader.engine.read_lines(larger))
        if views is not None:
            views.append(dict(source="zoom4",text=check))
        return text==check
    except (OSError,RuntimeError,ValueError,cv2.error):
        return False


def checked(page, other=None, *, reader=None, frame=None, views=None):
    text, reasons=assess(page["text"],other)
    # A single rectangular block by itself is not an OCR disagreement.
    # Never clear a real warning emitted by layout, word recovery, or learning.
    if (_complete_match(page,other) and not _HIGH_RISK.search(text)
            and page["warnings"] in (("single-region",),()) and text==page["raw"]):
        if not reasons and page["warnings"]==("single-region",):
            page.update(review=False,warnings=())
            return page
        if (reasons==("verify-values",) and not (page["review"] and not page["warnings"])
                and _confirm_code(reader,frame,text,views)):
            page.update(review=False,warnings=())
            return page
    if reasons:
        page.update(text=text, review=True,
                    warnings=tuple(dict.fromkeys((*page["warnings"],*reasons))))
    return page


def _plain_sentence(text):
    words=text.rstrip(".!?").split()
    return (4 <= len(words) <= 40 and text.endswith((".","?","!"))
            and all(w.isascii() and w.isalpha() and _known(w) for w in words))


def _similarity(a,b):
    from difflib import SequenceMatcher
    return SequenceMatcher(None,a.lower(),b.lower()).ratio()


_STRUCTURED = re.compile(r"[\d@$/\\%_=<>+£€¥°µ±×]|[A-Z]{2,}")
_NEGATION = re.compile(r"\b(?:no|not|never|without|except|unless|only)\b|n't\b",re.I)


def _prose_parts(line):
    # Freeze whole tokens containing numbers, codes and symbols. Keep the
    # token after a numeric measurement too, including case-sensitive units.
    anchors=[]
    prose=[]
    after_number=False
    for i,w in enumerate(line.split()):
        if after_number or _STRUCTURED.search(w):
            anchors.append((i,w))
        else:
            prose.append(w)
        # OCR can replace a sign or separator with a bullet. Preserve the
        # following token whenever a numeric fragment may precede a unit.
        after_number=bool(re.search(r"\d",w))
    return anchors,prose


def _prefer_line(a,b):
    if (a==b or not b.endswith((".","?","!")) or
            (a[-1] in ".?!" and a[-1]!=b[-1]) or
            _NEGATION.findall(a.lower())!=_NEGATION.findall(b.lower())):
        return False
    fixed,left=_prose_parts(a[:-1] if a[-1] in ".?!" else a)
    other,right=_prose_parts(b[:-1])
    # A cleaner-looking ending does not justify losing a complete word.
    if fixed!=other or len(right)<len(left) or not 4<=len(right)<=40 or len(left)<2:
        return False
    if not all(w.isascii() and w.isalpha() and _known(w) for w in right):
        return False
    if any(x.lower()==y.lower() for x,y in zip(right,right[1:])):
        return False
    # Require shared word anchors. Do not replace one clean sentence with
    # another for a change of terminology, case, or an unsupported omission.
    x,y=[w.lower() for w in left],[w.lower() for w in right]
    if len(set(x).intersection(y))<2:
        return False
    damaged=any(not w.isascii() or not _known(w) for w in left if len(w)>1)
    clipped=False
    if not fixed and len(y)>len(x) and len(x)>=3:
        words=iter(y)
        clipped=all(w in words for w in x)
    if not (clipped or damaged):
        return False
    if _similarity(a,b)>=.60:
        return True
    # Heavy clipping can leave only a fragment. Require an ordered
    # subsequence and several distinct anchors, never just a common pair.
    return (clipped and a[-1] not in ".?!" and len(set(x))>=3 and
            len(y)<=4*len(x) and any(len(w)>=4 for w in x))


def select_prose(first, zoom, *, bands):
    """Use only observed lines. The ink-band count is independent of both reads."""
    if first==zoom or not first.strip() or not zoom.strip():
        return first
    left,right=first.splitlines(),zoom.splitlines()
    if (not 1<=bands<=6 or bands!=len(right) or not left or
            any(not line.strip() or len(line)>240 or "\t" in line for line in left+right)):
        return first
    if len(left)==len(right):
        return "\n".join(b if _prefer_line(a,b) else a for a,b in zip(left,right))
    if len(left)+1==len(right):
        # Permit just one visible missing prose line. Do not borrow values
        # from the adjacent row or replace the lines we already have.
        matches=[]
        for i,line in enumerate(right):
            if _STRUCTURED.search(line) or not _plain_sentence(line):
                continue
            rest=right[:i]+right[i+1:]
            if all(_similarity(a,b)>=.55 and _similarity(a,line)<.45
                   for a,b in zip(left,rest)):
                matches.append(i)
        if len(matches)==1:
            i=matches[0]
            return "\n".join(left[:i]+[right[i]]+left[i:])
    return first


def review_windows(reader, frame, *, strict_review=False):
    """Read one decoded frame with a borrowed reader, preserving the page evidence.

    Region boxes refer to the input pixels. Views are whole-page readings,
    not field-level candidates. A strict caller cannot lose an existing flag.
    """
    from .router import OCRRouter
    from dataclasses import replace

    with OCRRouter({"windows": reader}, strategy="adaptive") as router:
        page = router.read_page(frame, smart=True, strict_review=strict_review)
    views = [dict(source="page", text=page.text)]
    words=[]
    other = second_view(reader, frame, page, word_boxes=words)
    if other is not None:
        views.append(dict(source="zoom3", text=other))
    decision = checked(dict(text=page.text, raw=page.raw, review=page.review_required,
                            warnings=page.warnings), other, reader=reader, frame=frame, views=views)
    flags = tuple(decision["warnings"])
    review = decision["review"]
    if (review and other and other!=decision["text"] and
            7 <= page.regions[0].result.ink_height <= 10.5 and
            "check-table-order" not in flags):
        import cv2
        from .layout import ink_bands
        from .adaptive import _dark_background
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        bands=ink_bands(gray.tobytes(),gray.shape[1],gray.shape[0],dark=_dark_background(gray))
        selected=select_prose(decision["text"],other,bands=len(bands))
        if selected!=decision["text"]:
            decision["text"]=selected
            flags=flags+("zoom-line-preview",)
    if not decision["text"].strip():
        flags = tuple(dict.fromkeys((*flags, "empty-reading")))
        review = True
    if strict_review:
        flags = tuple(dict.fromkeys((*page.warnings, *flags)))
        review = review or page.review_required
    evidence = dict(policy="shared", regions=[list(map(int,r.box)) for r in page.regions],
                    views=views)
    from .technical import review_technical
    import cv2
    try:
        preview,fields=review_technical(reader,frame,decision["text"],other,words)
    except (RuntimeError,OSError,ValueError,cv2.error):
        # Keep the original evidence if the optional geometry pass fails.
        preview,fields=decision["text"],[]
        flags+=("technical-unavailable",)
        review=True
    if fields:
        evidence["fields"]=fields
        if preview!=decision["text"]:
            flags+=("technical-preview",)
            decision["text"]=preview
            review=True
        if any(f["review_required"] for f in fields):
            flags+=("check-fields",)
            review=True
    return replace(page, text=decision["text"], review_required=review, warnings=flags), evidence
