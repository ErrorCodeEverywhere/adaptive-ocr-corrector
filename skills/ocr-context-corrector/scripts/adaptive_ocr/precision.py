"""Local evidence gate for English project name suggestions."""
import re


_LEFT = re.compile(r"(?<![\w./@#\\-])([A-Za-z]{3,40}) +$")
_RIGHT = re.compile(r"^ +([A-Za-z]{3,40})(?![\w/@#\\-]|\.\w)")


def _anchors(left, right):
    before = _LEFT.search(left)
    after = _RIGHT.match(right)
    if not (before and after):
        return None
    a, b = before[1].casefold(), after[1].casefold()
    return (a, b) if a != b else None


def check_local(choice, evidence, raw, left, right):
    """Require a pair of adjacent cues observed together for this spelling."""
    if not choice or choice[0] != "edit":
        return choice
    _, target, basis, _, files = choice
    anchors = _anchors(left, right)
    if not anchors:
        return ("conflict", (target,), "missing-local-pair")
    pair = frozenset(anchors)
    catalog = evidence.contexts.get(target, ())
    confirmed = [hints for word, hints in evidence.confirmed.get(raw.casefold(), ())
                 if word == target]
    if basis == "context-repeat" and not any(pair & hints for hints in confirmed):
        return ("conflict", (target,), "distant-confirmation")
    if any(pair <= hints for hints in catalog) or any(pair <= hints for hints in confirmed):
        return ("edit", target, basis, tuple(sorted(pair)), files)
    reason = "unconfirmed-repeat" if basis == "context-repeat" else "nonlocal-transfer"
    return ("conflict", (target,), reason)
