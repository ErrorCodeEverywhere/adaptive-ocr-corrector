"""Rank withheld English spellings for a person to check. No learning or edits."""
from collections import Counter, defaultdict
import re

from .active import ReviewItem, _key
from .context import slug
from .project import _clean_spans, _segments
from .safeguards import changes_meaning


_TOKEN = re.compile(r"(?<![\w./@#\\-])[A-Za-z]{3,40}(?![\w/@#\\-]|\.\w)")
_WORD = re.compile(r"[A-Za-z]{3,40}")


def _neighbors(part, start, end):
    left = re.search(r"(?<![\w./@#\\-])([A-Za-z]{3,40}) +$", part[max(0,start-70):start])
    right = re.match(r" +([A-Za-z]{3,40})(?![\w/@#\\-]|\.\w)", part[end:end+70])
    return (left[1].lower() if left else "", right[1].lower() if right else "")


def _collect(model, records, evidence):
    names = set()
    contexts = defaultdict(set)
    occurrences = Counter()
    pending = []
    for record in records:
        if not isinstance(record, dict) or set(record) - {"id", "text", "protected_spans"}:
            raise ValueError("Expected id, text and optional protected_spans")
        name = slug(record.get("id"))
        text = record.get("text")
        protected = record.get("protected_spans", ())
        if name in names or not isinstance(text, str) or not isinstance(protected, (tuple, list)):
            raise ValueError("Use distinct record IDs, text and an optional array of protected spans")
        names.add(name)
        spans = _clean_spans(text, protected)
        result = model.review(text, precision=True, active_transfer=True, language="en",
                              mode="light", protected_spans=protected)
        conflicts = {(c["start"], c["end"]): c for c in result.conflicts}
        known = total = 0
        local = []
        for offset, part in _segments(text, spans):
            for token in _TOKEN.finditer(part):
                word = token[0].lower()
                total += 1
                known += int(word in evidence.spellings or word in evidence.english)
                occurrences[word] += 1
                neighbors = _neighbors(part, *token.span())
                contexts[word, neighbors].add(name)
                c = conflicts.get((offset + token.start(), offset + token.end()))
                if c:
                    local.append((c, neighbors))
        pending.extend((name, c, neighbors, (total-known)/max(total, 1))
                       for c, neighbors in local)
    return pending, contexts, occurrences


def rank_conflicts(model, records, *, limit=10):
    """Return at most limit pending English words, retaining distinct occurrences."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    index = model._snapshot()
    evidence = index.evidence()
    answered = {x["id"] for x in index._feedback}
    pending, contexts, occurrences = _collect(model, records, evidence)
    items = []
    for name, c, neighbors, noise in pending:
        raw = c["raw"]
        word = raw.lower()
        cues = tuple(dict.fromkeys(x for x in neighbors if x)) or (word,)
        uid = _key(model.project, model.engine, name, c["start"], raw, cues)
        if uid in answered:
            continue
        options = c["candidates"]
        target = options[0] if len(options) == 1 and _WORD.fullmatch(options[0]) else None
        reasons = [c.get("reason", "ambiguous")]
        strength = 0
        docs = len(contexts[word, neighbors])
        # A repeated raw spelling in the same surroundings can be legitimate.
        if docs >= 2:
            strength -= min(3, docs-1)*6
            reasons.append("consistent-reading")
        if occurrences[word] == 1:
            strength += 4
            reasons.append("rare-reading")
        if target and not changes_meaning(word, target.lower()):
            t = target.lower()
            pair = set(cues)
            confirmed = [h for correct,h in evidence.confirmed.get(word, ()) if correct == target]
            if any(pair & hints for hints in confirmed):
                strength += 5
                reasons.append("local-feedback")
            if target in evidence.files:
                strength += 2
                reasons.append("catalog")
            if all(neighbors) and len(pair) == 2:
                support = contexts.get((t, neighbors), set())
                if support - {name}:
                    strength += 20
                    reasons.append("same-context-alternative")
            if occurrences[t] > occurrences[word]:
                strength += 3
                reasons.append("more-common-alternative")
            if noise >= .25:
                strength += 2
                reasons.append("many-unfamiliar-words")
        else:
            target = None
            strength -= 10
            reasons.append("manual-choice")
        items.append(ReviewItem(uid, model.project, model.engine, name, c["start"], c["end"],
                                raw, target, cues, occurrences[word], docs, strength, tuple(reasons)))
    return tuple(sorted(items, key=lambda r: (-r.priority, r.record_id, r.start, r.end))[:limit])


def plan_reviews(model, records, *, limit=10):
    """Fill a single review budget with conflicts, then other spelling questions.

    The second pass supplies cold-start candidates. Its scores are not
    comparable with conflict priorities. Keep the two lists in their own order.
    """
    from dataclasses import replace

    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    batch = tuple(records)
    strict = model.rank_conflicts(batch, limit=limit)
    items = [replace(item, reasons=("precision",) + item.reasons) for item in strict]
    if len(items) == limit:
        return tuple(items)
    # The fallback groups spellings, so at most one group per strict
    # spelling can be redundant. Avoid double-counting an ambiguous group.
    blocked = {item.raw.casefold() for item in strict}
    for item in model.select_reviews(batch, limit=limit):
        if item.raw.casefold() in blocked:
            continue
        items.append(replace(item, reasons=("discovery",) + item.reasons))
        if len(items) == limit:
            break
    return tuple(items)
