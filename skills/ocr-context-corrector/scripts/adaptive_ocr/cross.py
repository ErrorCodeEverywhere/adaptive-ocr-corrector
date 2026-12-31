"""Compare two value audits from the same crop, preserving the primary preview."""
from dataclasses import dataclass
from typing import Optional

from .values import ValueCheck, _differences, _display, _parse


@dataclass(frozen=True)
class ValueComparison:
    primary: ValueCheck
    secondary: ValueCheck
    status: str
    priority: str
    review_required: bool
    differences: tuple
    secondary_support: int
    suggestion: Optional[str]


def _consistent(check):
    if not check.readings or not _parse(check.text.strip()):
        return False
    if any(w not in {"rendered-notation", "disagreement", "spacing"} for w in check.warnings):
        return False
    return all(_display(x.strip()) == check.text.strip() for x in check.readings)


def compare_values(primary, secondary):
    """Compare two engines. Caller must align fields and supply the same constraints.

    A second engine cannot clear an existing review request. A weak mismatch
    stays visible as inconclusive evidence. Confidence is never a probability.
    """
    if not isinstance(primary, ValueCheck) or not isinstance(secondary, ValueCheck):
        raise ValueError("Supply two ValueCheck results for the same field")
    if primary is secondary:
        raise ValueError("Use a separate reading for the second engine")
    a,b = primary.text.strip(),secondary.text.strip()
    support = sum(_display(x.strip())==b for x in secondary.readings)
    strong = _consistent(secondary)
    required = primary.review_required
    priority = "normal" if required else "low"
    suggestion = None
    differences = ()
    if not b or any(w in secondary.warnings for w in
                     ("incomplete-first","retry-failed","unreliable-retry")):
        status = "unavailable"
        differences = ("secondary-unavailable",)
    elif a==b and _parse(a) and strong:
        status = "agreement"
        if all(w in {"rendered-notation", "disagreement", "spacing"} for w in primary.warnings):
            priority = "low"
    elif a==b:
        status = "inconclusive"
    else:
        differences = tuple(_differences(_parse(a),_parse(b)))
        if a and "".join(a.split())=="".join(b.split()):
            status = "spacing"
            differences = ("spacing",)
        elif strong:
            status = "conflict"
            required = True
            priority = "high"
            suggestion = b
        else:
            status = "inconclusive"
    return ValueComparison(primary,secondary,status,priority,required,differences,support,suggestion)


def cross_check_value(primary, other, source, *, expected_unit=None,
                      decimal_places=None, decimal_mark=".", max_retries=2, protected_boxes=()):
    """Load one crop once and independently audit it with two local readers."""
    from .image import OCR, _frame
    if not isinstance(other,OCR) or primary.engine is other.engine:
        raise ValueError("Supply a different OCR engine")
    def identity(engine):
        return getattr(engine,"backend",None) or getattr(engine,"engine",None)
    tag = identity(primary.engine)
    if isinstance(tag,str) and tag and tag==identity(other.engine):
        raise ValueError("Select two different engine profiles")
    if tuple(protected_boxes):
        raise ValueError("Redact private information before comparing fields")
    frame = _frame(source)
    options = dict(expected_unit=expected_unit, decimal_places=decimal_places,
                   decimal_mark=decimal_mark,max_retries=max_retries)
    first = primary.read_value(frame.copy(),**options)
    second = other.read_value(frame,**options)
    return compare_values(first,second)
