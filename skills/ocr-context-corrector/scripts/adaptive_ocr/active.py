"""Rank review work without storing observations or accepting a prediction as truth."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import builtins
import keyword
import json
import re
from string import ascii_lowercase
from typing import Optional

from .chinese import _GUARD, _segment, tables
from .context import slug
from .document import _cost
from .project import _clean_spans, _segments, _LATIN, _HAN
from .safeguards import changes_meaning
from .sources import compact
from .transfer import replace_once


# Technical names may be missing from a general pronunciation dictionary.
# A learned character swap alone must not rewrite language primitives.
_RESERVED = frozenset(dir(builtins)) | frozenset(keyword.kwlist) | frozenset(
    getattr(keyword, "softkwlist", ()))


@dataclass(frozen=True)
class ReviewItem:
    id: str
    project: str
    engine: Optional[str]
    record_id: str
    start: int
    end: int
    raw: str
    proposed: Optional[str]
    cues: tuple
    occurrences: int
    documents: int
    priority: int
    reasons: tuple


def _key(project, engine, record, start, raw, cues):
    data = json.dumps([project, engine, record, start, raw, cues], ensure_ascii=True)
    return "al-" + sha256(data.encode()).hexdigest()[:32]


def _neighbors(word, lex):
    # One edit only. Multiple candidates are useful for review, never a vote.
    for i in range(len(word) + 1):
        left, right = word[:i], word[i:]
        if right and left + right[1:] in lex:
            yield left + right[1:]
        for c in ascii_lowercase:
            if right and left + c + right[1:] in lex:
                yield left + c + right[1:]
            if left + c + right in lex:
                yield left + c + right


def _han_candidates(part):
    for run in _HAN.finditer(part):
        lex, shapes = tables()
        text = run.group()
        spans = _segment(text, lex)
        for (a, b), (_, c) in zip(spans, spans[1:]):
            word = text[a:c]
            if c-a != 2 or word in lex or any(ch in _GUARD for ch in word):
                continue
            options = set()
            for i, ch in enumerate(word):
                for x in shapes.get(ch, ""):
                    target = word[:i] + x + word[i+1:]
                    if x not in _GUARD and lex.get(target, 0) >= 500:
                        options.add(target)
            if options:
                yield run.start()+a, run.start()+c, options


def _hints(part, a, b):
    pattern = r"[A-Za-z]{3,24}|[一-鿿]{2,4}"
    left = re.findall(pattern, part[max(0, a-48):a].casefold())
    right = re.findall(pattern, part[b:b+48].casefold())
    # An isolated term has no neighboring cue. Its own form can support a
    # repeated occurrence, but cannot by itself unlock a one-off project edit.
    return tuple(dict.fromkeys(left[-2:] + right[:2])) or (part[a:b].casefold(),)


def _pattern(raw, target):
    if target and len(raw) == len(target):
        diff = [(a, b) for a, b in zip(raw.casefold(), target.casefold()) if a != b]
        if len(diff) == 1:
            return diff[0]
    return None


def select_reviews(model, records, *, limit=10):
    """Group similar questions and rank a batch. No images, labels or disk writes."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    index = model._snapshot()
    groups = defaultdict(list)
    patterns = defaultdict(set)
    seen = set()
    lookup = {}
    for record in records:
        if not isinstance(record, dict) or set(record) - {"id", "text", "protected_spans"}:
            raise ValueError("Expected id, text and optional protected_spans")
        name = slug(record.get("id"))
        text = record.get("text")
        if name in seen or not isinstance(text, str):
            raise ValueError("Supply text with a distinct record id")
        seen.add(name)
        protected = record.get("protected_spans", ())
        if not isinstance(protected, (list, tuple)):
            raise ValueError("Expected an array of protected spans")
        spans = _clean_spans(text, protected)
        for base, part in _segments(text, spans):
            choices = {(a, b): opts for a, b, opts in _han_candidates(part)}
            for match in _LATIN.finditer(part):
                raw = match.group()
                word = raw.lower()
                if not 4 <= len(raw) <= 32 or word in index.english or word in index.votes:
                    continue
                if word not in lookup:
                    lookup[word] = set(_neighbors(word, index.english))
                if lookup[word]:
                    choices[match.span()] = lookup[word]
            # Include actual project proposals and spelling conflicts even
            # when a general dictionary cannot suggest a neighbor.
            project = set()
            if index.cues:
                spans_here = [m.span() for m in _LATIN.finditer(part)]
                for run in _HAN.finditer(part):
                    for length in index.han:
                        spans_here.extend((i, i+length) for i in range(run.start(), run.end()-length+1))
                for a, b in spans_here:
                    if not 2 <= b-a <= 48:
                        continue
                    choice = index.get(part[a:b], part[max(0, a-70):a], part[b:b+70])
                    if choice and choice[0] in ("edit", "conflict"):
                        choices[a, b] = {choice[1]} if choice[0] == "edit" else set(choice[1])
                        project.add((a, b))
                    elif choice and choice[0] == "keep":
                        choices.pop((a, b), None)
            for (a, b), options in choices.items():
                raw = part[a:b]
                key = compact(raw)
                if key in index.votes:
                    continue
                target = next(iter(options)) if len(options) == 1 else None
                possible = {pair for word in options if (pair := _pattern(raw, word))}
                for pair in possible:
                    patterns[pair].add(key)
                groups[key].append(((a, b) in project, name, base+a, raw, target,
                                    _hints(part, a, b), possible))
    items = []
    for group in groups.values():
        known, name, start, raw, target, cues, possible = min(
            group, key=lambda r: (not r[0], r[1], r[2]))
        if len({r[4] for r in group}) > 1:
            target = None
            possible = set()
        docs = len({r[1] for r in group})
        related = max((len(patterns[pair]) for pair in possible), default=0)
        priority = 5*min(docs-1, 4) + min(len(group)-1, 4)
        reasons = ["project" if known else "dictionary"]
        if len(group) > 1:
            reasons.append("repeated")
        if related >= 2:
            reasons.append("shared-confusion")
            priority += 3*min(related-1, 4)
        if not target:
            reasons.append("ambiguous")
        priority += 6*known + 3*bool(target) + min(len(raw), 8)//3
        if target and not known and changes_meaning(raw.casefold(), target.casefold()):
            target = None
            priority -= 3
            reasons.append("check-meaning")
        uid = _key(model.project, model.engine, name, start, raw, cues)
        items.append(ReviewItem(uid, model.project, model.engine, name, start, start+len(raw),
                                raw, target, cues, len(group), docs, priority, tuple(reasons)))
    return tuple(sorted(items, key=lambda r: (-r.priority, r.record_id, r.start, r.end))[:limit])


def confirm(model, item, actual, *, source):
    """Save one checked answer. To change it, retract the previous answer first."""
    if (not isinstance(item, ReviewItem) or item.project != model.project or item.engine != model.engine
            or item.end != item.start + len(item.raw)
            or item.id != _key(model.project, model.engine, item.record_id, item.start, item.raw, item.cues)):
        raise ValueError("Review item or scope changed")
    if not isinstance(actual, str) or not re.fullmatch(r"[A-Za-z]{2,48}|[一-鿿]{2,16}", actual):
        raise ValueError("Verify a single unprotected word")
    if bool(_LATIN.fullmatch(actual)) != bool(_LATIN.fullmatch(item.raw)):
        raise ValueError("Keep the script of the original word")
    label = dict(id=item.id, raw=item.raw, actual=actual, cues=list(item.cues), source=source)
    model._engine._request({"feedback": [label]}, save=True, allow_new=True, confirm_only=True)
    model._index = None
    return item.id


def transfer(index, raw):
    """Use verified visual neighbors for Han and isolated errors for English."""
    if raw in _RESERVED or raw in index.spellings or len(index.votes.get(raw, ())) > 1:
        return None
    if _HAN.fullmatch(raw) and len(raw) in (2, 3, 4):
        votes = index.votes.get(raw, ())
        if len(votes) != 1:
            return None
        target = next(iter(votes))
        lex, shapes = tables()
        if raw in lex or lex.get(target, 0) < 500 or len(raw) != len(target):
            return None
        pair = _pattern(raw, target)
        if pair and not _GUARD.intersection(pair) and pair[1] in shapes.get(pair[0], ""):
            return ("edit", target, "verified-repeat", (), ())
        return None
    if not re.fullmatch("[a-z]{4,32}", raw) or raw in index.english:
        return None
    votes = index.votes.get(raw, ())
    if votes:
        targets = {w for w in votes if w in index.english and _cost(raw, w) == 1}
        basis = "verified-repeat"
    else:
        targets = {candidate for a, b in index.learned if a in raw
                   for candidate in replace_once(raw, a, b) if candidate in index.english}
        basis = "verified-transfer"
    if len(targets) == 1:
        target = targets.pop()
        if not changes_meaning(raw, target):
            return ("edit", target, basis, (), ())
    return None
