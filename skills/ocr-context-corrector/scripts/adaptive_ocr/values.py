"""Read-only comparison for isolated numeric fields. Never parse as a float."""
from dataclasses import dataclass
import re
from typing import Optional

# Preserve the exact digit strings, sign, delimiters and unit case. In
# particular, NFKC would erase distinctions such as m² vs m2.
_NUMBER = r"(?:[0-9]+(?:[.,][0-9]+)*|[.,][0-9]+)"
_SIGN = r"[+\-−±]?"
_POWER = r"(?:[eE][+\-−]?[0-9]+|[×x][ \t]*10(?:\^[+\-−]?[0-9]+|[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+))"
_UNIT = r"[A-Za-z°µμΩ%‰℃℉][A-Za-z0-9°µμΩ%‰℃℉·/^²³⁰¹⁴⁵⁶⁷⁸⁹⁻\-]{0,31}"
_FIELD = re.compile(
    r"(?P<relation><=|>=|[<>≤≥≈=])?[ \t]*(?P<sign>" + _SIGN + r")"
    r"(?P<currency>[$£€¥]?)(?P<number>" + _NUMBER + r")"
    r"(?:[ \t]*(?P<exp>" + _POWER + r"))?"
    r"(?:[ \t]*±[ \t]*(?P<tolerance>" + _NUMBER + r"))?"
    r"(?:[ \t]*(?P<unit>" + _UNIT + r"))?")
_MARKERS = re.compile(r"(?<![\w.,])(?:(?:<=|>=|[<>≤≥≈=])[ \t]*)?" + _SIGN
                      + r"[$£€¥]?" + _NUMBER + r"(?:[ \t]*" + _POWER + r")?"
                      + r"(?:[ \t]*±[ \t]*" + _NUMBER + r")?")


@dataclass(frozen=True)
class ValueCheck:
    raw: str
    text: str
    readings: tuple
    alternative: Optional[str]
    status: str
    review_required: bool
    warnings: tuple


def _check_format(unit, decimal_places, decimal_mark):
    if decimal_places is not None and (type(decimal_places) is not int or not 0<=decimal_places<=18):
        raise ValueError("decimal_places must be an integer from 0 to 18")
    if decimal_mark not in (".",","):
        raise ValueError("Choose a dot or comma as decimal_mark")
    if unit is not None and (not isinstance(unit, str) or not _FIELD_UNIT.fullmatch(unit)):
        raise ValueError("Expected a short unit such as mW, %, or kg/m³")


_FIELD_UNIT = re.compile(_UNIT)


def quantity_spans(text):
    """Offsets for numeric expressions and adjacent short units in mixed text.

    Pass these spans to correct_text() or review(). This conservative helper
    may also protect a short prose word immediately following a number.
    """
    if not isinstance(text, str):
        raise ValueError("Expected a string")
    result = []
    for match in _MARKERS.finditer(text):
        start, end = match.span()
        start += len(match[0]) - len(match[0].lstrip())
        unit = re.match(r"[ \t]*(" + _UNIT + r")", text[end:end+40])
        if unit and (len(unit[1])<=6 or not unit[1].isalpha()):
            end += unit.end()
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start,end))
    return tuple(result)


def _parse(s):
    if len(s)>256:
        return None
    m = _FIELD.fullmatch(s)
    if m is None or (m["unit"] and re.fullmatch(r"[eE][+\-−]?",m["unit"])):
        return None
    n = m["number"]
    if n.count(".")+n.count(",")>1:
        if not re.fullmatch(r"(?:[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]{1,3}(?:\.[0-9]{3})+(?:,[0-9]+)?)",n):
            return None
    return m


def _differences(a, b):
    if not a or not b:
        return ["unparsed-reading"]
    flags = []
    for field in ("relation", "sign", "currency", "exp", "tolerance", "unit"):
        if a[field] != b[field]:
            if field=="unit" and (a[field] or "").casefold()==(b[field] or "").casefold():
                flags.append("unit-case")
            else:
                flags.append("exponent" if field=="exp" else field)
    if re.sub(r"[0-9]","",a["number"])!=re.sub(r"[0-9]","",b["number"]):
        flags.append("separator")
    elif a["number"]!=b["number"] and re.sub(r"[.,]","",a["number"])==re.sub(r"[.,]","",b["number"]):
        flags.append("separator")
    if re.sub(r"[.,]","",a["number"])!=re.sub(r"[.,]","",b["number"]):
        flags.append("digits")
    return flags or ["spacing"]


def _format_issues(parsed, unit, places, mark):
    issues = []
    if unit is not None and (not parsed or parsed["unit"] != unit):
        issues.append("unexpected-unit")
    if places is not None:
        number = parsed["number"] if parsed else ""
        other = "," if mark == "." else "."
        integer, sep, fraction = number.partition(mark)
        groups = integer.split(other)
        valid = (len(groups)==1 or (1<=len(groups[0])<=3 and
                 all(len(g)==3 and g.isdigit() for g in groups[1:])))
        if (not number or not valid or (places==0 and sep) or
                (places and (not sep or not fraction.isdigit() or len(fraction)!=places))):
            issues.append("unexpected-decimals")
    return issues


def _display(text):
    """Decode only a whole, literal measurement. Never evaluate TeX or edit digits."""
    if len(text)>256 or text.count("$")!=2:
        return text
    left, body, tail = text.split("$")
    body = body.strip()
    number = r"[+\-−]?[0-9]+(?:[.,][0-9]+)?"
    power = re.fullmatch(r"\^\s*\{([23])\}", body)
    if power and not tail and re.fullmatch(number + r"[ \t]*[A-Za-z]+(?:/[A-Za-z]+)?[ \t]*", left):
        return left.rstrip()+{"2":"²","3":"³"}[power[1]]
    if not re.fullmatch(number+r"[ \t]*",left):
        return text
    if not tail:
        if body == r"\Omega":
            return left+"Ω"
        degree = re.fullmatch(r"\^\s*\{\\circ\}\s*(?:([CF])|\\mathrm\{([CF])\})",body)
        if degree:
            return left+"°"+(degree[1] or degree[2])
        scale = re.fullmatch(r"\\times\s*10\^\{([0-9])\}",body)
        if scale:
            return left+"× 10"+"⁰¹²³⁴⁵⁶⁷⁸⁹"[int(scale[1])]
    if body == r"\pm" and re.fullmatch(r"[ \t]*[0-9]+(?:[.,][0-9]+)?",tail):
        return left+"± "+tail.lstrip()
    return text


def audit_value(raw, *, readings=(), expected_unit=None, decimal_places=None, decimal_mark="."):
    """Compare a single field with up to two readings, keeping raw verbatim."""
    _check_format(expected_unit,decimal_places,decimal_mark)
    if not isinstance(raw,str) or not isinstance(readings,(tuple,list)) or len(readings)>2:
        raise ValueError("Supply one string and up to two comparison strings")
    if not all(isinstance(x,str) for x in readings):
        raise ValueError("Expected strings for comparison readings")
    source = raw.strip()
    proposed = _display(source)
    others = [_display(x.strip()) for x in readings]
    rendered = proposed != source and proposed in others and _parse(proposed) is not None
    s = proposed if rendered else source
    preview = raw.replace(source, s, 1) if rendered else raw
    parsed = _parse(s)
    flags = []
    if not parsed:
        flags.append("unparsed-field" if s else "empty-field")
    flags.extend(_format_issues(parsed,expected_unit,decimal_places,decimal_mark))
    if rendered:
        flags.append("rendered-notation")
    for value in others:
        if value != s:
            flags.append("disagreement")
            flags.extend(_differences(parsed, _parse(value)))
    alternative = None
    if len(others)==2 and others[0]==others[1] and "".join(others[0].split())!="".join(s.split()):
        candidate = _parse(others[0])
        if candidate and not _format_issues(candidate,expected_unit,decimal_places,decimal_mark):
            alternative = others[0]
    if flags == ["rendered-notation"]:
        state = "rendered"
    else:
        state = "review" if flags else ("consistent" if others else "unchecked")
    return ValueCheck(raw,preview,tuple(readings),alternative,state,state!="consistent",
                      tuple(dict.fromkeys(flags)))


def read_value(reader, source, *, expected_unit=None, decimal_places=None, decimal_mark=".",
               max_retries=2, protected_boxes=()):
    """Read a light-background value crop, preserving the first enlarged output."""
    from dataclasses import replace
    from .image import _frame
    from .value_frames import variants
    _check_format(expected_unit,decimal_places,decimal_mark)
    if type(max_retries) is not int or not 0<=max_retries<=2:
        raise ValueError("Value review supports 0, 1 or 2 additional readings")
    if tuple(protected_boxes):
        raise ValueError("Redact private information before value review")
    frame = _frame(source)
    if max_retries:
        from .image import _LIMIT
        h,w = frame.shape[:2]
        if (4*w+48)*(4*h+48)>_LIMIT:
            raise ValueError("Use a smaller, tightly cropped value field")
    first = reader.read(frame,mode="enlarge")
    checks = []
    flags = list(first.warnings)
    if getattr(first,"finish_reason","stop")!="stop":
        flags.append("incomplete-first")
    if max_retries:
        from itertools import islice
        for image in islice(variants(frame),max_retries):
            try:
                attempt = reader.read(image,mode="direct")
            except (ValueError, RuntimeError, OSError):
                flags.append("retry-failed")
                continue
            if getattr(attempt,"finish_reason","stop")!="stop" or attempt.warnings:
                flags.append("unreliable-retry")
            checks.append(attempt.raw)
    result = audit_value(first.raw,readings=checks,expected_unit=expected_unit,
                         decimal_places=decimal_places,decimal_mark=decimal_mark)
    if flags:
        result = replace(result,text=first.raw,status="review",review_required=True,alternative=None,
                         warnings=tuple(dict.fromkeys(flags+[x for x in result.warnings if x!="rendered-notation"])))
    return result
