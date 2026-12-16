"""Read-only review for a single block of text. Offsets always refer to the input."""
from collections import defaultdict
from dataclasses import dataclass
import re

from .engine import assess, passage_scores
from .match_fields import require_list, require_text
from .titles import contains
from .transfer import cue_hits

LEVELS = {"low": 1, "medium": 2, "high": 3}
PUNCT = ".,;!?()[]{}\"“”‘’，。；！？（）"


def confidence(row):
    """Ordinal evidence tiers for replacements, never a probability."""
    if row["status"] != "suggestion":
        return None
    basis = row.get("basis")
    if basis == "cross-word":
        return "medium"
    if basis == "confirmed":
        return "high"
    if basis in {"adaptive", "semantic", "shared-cues", "structure", "damaged-span", "alias"}:
        return "low"
    for candidate in row["candidates"]:
        if candidate["word"] != row["value"]:
            continue
        if basis == "project-pattern":
            strong = candidate.get("distinct_terms", 0) >= 5 or candidate.get("cue_sets", 0) >= 3
            return "medium" if strong else "low"
        if len(candidate.get("matched", [])) >= 2:
            return "high"
    return "medium"


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    value: str
    blocked: bool


def tokenize(text, intervals):
    ranges = []
    for span in require_list(intervals, "protected_spans", empty=True):
        if (not isinstance(span, (tuple, list)) or len(span) != 2
                or any(type(x) is not int for x in span)
                or not 0 <= span[0] < span[1] <= len(text)):
            raise ValueError("Use [start, end] offsets inside the original text")
        # A protected space or line break is also a hard boundary.
        start, end = span
        if start and text[start].isspace():
            start -= 1
        if end < len(text) and text[end - 1].isspace():
            end += 1
        ranges.append((start, end))
    ranges.sort()
    pointer = 0
    for match in re.finditer(r"\S+", text):
        raw = match.group()
        value = raw.strip(PUNCT)
        start = match.start() + len(raw) - len(raw.lstrip(PUNCT))
        end = start + len(value)
        while pointer < len(ranges) and ranges[pointer][1] <= match.start():
            pointer += 1
        blocked = (not value or len(value) > 256 or any(c.isdigit() or c in r"\/@:=_" for c in raw)
                   or (pointer < len(ranges) and ranges[pointer][0] < match.end()))
        yield Token(start, end, value, blocked)


def neighbors(tokens, text, i, count):
    """Do not take evidence across rows, wide column gaps or protected tokens."""
    sides = [[], []]
    for side, start, step in ((0, i, -1), (1, i + count - 1, 1)):
        j = start
        for _ in range(2):
            k = j + step
            if not 0 <= k < len(tokens) or tokens[k].blocked:
                break
            gap = text[tokens[min(j, k)].end:tokens[max(j, k)].start]
            if re.search(r"[\r\n\t]| {2,}", gap):
                break
            sides[side].append(tokens[k].value)
            j = k
    return " ".join(sides[0][::-1] + sides[1]).casefold()


def join_proposal(text, tokens, pos, transfer, splits):
    known = transfer.known
    if pos + 1 >= len(tokens):
        return None
    a, b = tokens[pos:pos + 2]
    if a.blocked or b.blocked:
        return None
    gap = text[a.end:b.start]
    wrapped = gap in ("\n", "\r\n") and a.value.endswith(("-", "\u00ad"))
    if gap != " " and not wrapped:
        return None
    left = a.value[:-1] if wrapped else a.value
    right = b.value
    if min(len(left), len(right)) < 2 or not left.isalpha() or not right.isalpha():
        return None
    merged = left + right
    if (len(merged) < 5 or len(merged) > 64 or (left + "-" + right).casefold() in known
            or (left.casefold() in known and right.casefold() in known)):
        return None
    if merged.casefold() in splits or (left + " " + right).casefold() in known:
        return None
    entries = transfer.term_forms.get(merged.casefold(), [])
    if len(entries) != 1:
        return None
    context = neighbors(tokens, text, pos, 2)
    spec = entries[0]
    excluded = spec.get("exclude", ())
    if transfer.equivalent(excluded, context) or any(contains(context, cue) for cue in excluded):
        return None
    cues = sorted(cue_hits(context, spec["cues"]))
    if not cues:
        aliases = sorted(transfer.equivalent(spec["cues"], context))
        if aliases:
            return merged, "line-wrap" if wrapped else "join", "low", aliases
        if not wrapped:
            return None
    return merged, "line-wrap" if wrapped else "join", "medium" if cues else "low", cues


def review_text(data, lookup, transfer):
    text = data["text"]
    level = data.get("min_confidence", "medium")
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if not isinstance(level, str) or level not in LEVELS:
        raise ValueError("min_confidence must be low, medium or high")
    splits = defaultdict(set)
    for phrase in require_list(data.get("phrases", []), "phrases", empty=True):
        parts = require_text(phrase, "phrase").split()
        if len(parts) != 2 or not all(w.isalpha() for w in parts):
            raise ValueError("Each phrase must contain two alphabetic words")
        if len(parts[0].casefold()) != len(parts[0]):
            raise ValueError("Phrase boundaries must be stable under case folding")
        splits["".join(parts).casefold()].add(len(parts[0]))
    tokens = list(tokenize(text, data.get("protected_spans", [])))
    readings = passage_scores(data, tokens)
    edits, pieces = [], []
    last = pos = 0
    while pos < len(tokens):
        token = tokens[pos]
        pos += 1
        if token.blocked:
            continue
        raw = token.value
        end = token.end
        scores = readings.get(token.start)
        row = lookup(raw, neighbors(tokens, text, pos - 1, 1), scores)
        change = None
        # An explicit two-word spelling can preserve letters that a weaker
        # token-level rule would drop. Never override confirmed/known words.
        cuts = splits.get(raw.casefold())
        inferred = row.get("basis") in {"adaptive", "semantic", "project-pattern", "shared-cues", "learned-span", "visual"}
        unknown = row["status"] == "review" and not row["candidates"]
        if (cuts and (unknown or inferred) and raw.casefold() not in transfer.known
                and raw.isalpha() and len(raw) == len(raw.casefold())):
            if len(cuts) == 1:
                cut = next(iter(cuts))
                change = (raw[:cut] + " " + raw[cut:], "split", "medium", [])
        elif row["status"] == "suggestion":
            selected = next(c for c in row["candidates"] if c["word"] == row["value"])
            change = (row["value"], row["basis"], confidence(row),
                      selected.get("ranking", selected.get("semantic", selected.get("shared", selected["matched"]))))
        elif unknown and not cuts and raw.casefold() not in transfer.known:
            change = join_proposal(text, tokens, pos - 1, transfer, splits)
            if change:
                end = tokens[pos].end
                pos += 1
        if change is None:
            continue
        replacement, reason, strength, matched = change
        applied = LEVELS[strength] >= LEVELS[level]
        # Word scores say nothing about whitespace at a token boundary.
        ocr = None if reason in {"split", "join", "line-wrap"} else assess(raw, replacement, scores)
        if ocr and ocr["action"] == "hold":
            applied = False
        edits.append(dict(start=token.start, end=end, raw=text[token.start:end], text=replacement,
                          basis=reason, confidence=strength, applied=applied, evidence=matched))
        if ocr:
            edits[-1]["ocr_evidence"] = ocr
        if applied:
            pieces.extend((text[last:token.start], replacement))
            last = end
    pieces.append(text[last:])
    return {"raw": text, "text": "".join(pieces), "edits": edits}
