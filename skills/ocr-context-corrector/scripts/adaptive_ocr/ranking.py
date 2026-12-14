"""A conservative second pass for unconfirmed, shape-supported candidates."""
from collections import defaultdict

from .engine import assess
from .semantic import STOP, fragments
from .titles import distance
from .transfer import trigrams

MIN_SCORE = 7
MIN_LEAD = 3


def _deletions(word):
    for i in range(len(word)):
        yield word[:i] + word[i + 1:]


def closer_terms(raw, transfer):
    """Find one-edit competitors omitted by the learned shape rules."""
    if transfer.deletions is None:
        index = defaultdict(set)
        for term in transfer.known:
            if term.isascii() and term.isalpha() and 3 <= len(term) <= 64:
                for key in _deletions(term):
                    index[key].add(term)
        transfer.deletions = index
    possible = set(transfer.deletions.get(raw, ()))
    for key in _deletions(raw):
        if key in transfer.known:
            possible.add(key)
        possible.update(transfer.deletions.get(key, ()))
    return sorted(w for w in possible if distance(raw, w) <= 10)


def score_candidate(raw, word, terms, transfer, neighbors):
    """Return bounded evidence points, never a probability or training label."""
    target = word.casefold()
    if (word not in terms or not target.isascii() or not target.isalpha()
            or not 5 <= len(target) <= 64 or abs(len(target) - len(raw)) > 2):
        return None
    if transfer.targets.get(raw, set()) - {word}:
        return None
    shape = transfer.by_shape.get(raw, {}).get(word, 0)
    repeats = len(transfer.repeats.get((raw, word), ()))
    # A catalog entry or a single declared spelling alone is insufficient.
    if shape < 2 and repeats < 2 and not (repeats and len(terms[word]["cues"]) >= 2):
        return None
    if len(raw) == 4 and shape < 3 and repeats < 2:
        return None
    # Removing an entire prefix or suffix could lose a word boundary.
    if len(raw) >= len(target) + 2 and (raw.endswith(target) or raw.startswith(target)):
        return None
    cost = distance(raw, target)
    if cost > 20:
        return None
    cues = terms[word]["cues"]
    points = {
        "shape": min(4, shape),
        "feedback": min(4, 2 * repeats),
        "similarity": 3 if cost <= 10 else 2,
        "vocabulary": int(len(cues) >= 2),
        "context": 1 + int(len(neighbors) >= 2),
    }
    return {"score": sum(points.values()), "points": points, "edit_cost": cost,
            "distinct_targets": shape, "distinct_cue_sets": repeats}


def rank_unresolved(row, text, terms, transfer, scores=None):
    """Suggest a candidate only after the established checks have abstained."""
    items = row["candidates"]
    if row["status"] != "review" or not items or len(items) > 8 or not text:
        return
    if any(c["matched"] or c.get("shared") or c["excluded_by"] for c in items):
        return
    raw = row["raw"].casefold()
    if (not raw.isascii() or not raw.isalpha() or not 4 <= len(raw) <= 64
            or raw in STOP or raw in transfer.known or not trigrams(raw) - transfer.grams):
        return
    nearby = set(fragments(text)) - {raw}
    if not nearby:
        return
    scored = []
    for candidate in items:
        evidence = score_candidate(raw, candidate["word"], terms, transfer, nearby)
        if evidence is not None:
            reading = assess(row["raw"], candidate["word"], scores)
            if reading and reading["action"] == "weak-reading":
                evidence["points"]["ocr"] = 1
                evidence["score"] += 1
            candidate["ranking"] = evidence
            scored.append(candidate)
    if not scored:
        return
    items.sort(key=lambda c: (-c.get("ranking", {}).get("score", -1), c["word"]))
    scored = [c for c in items if "ranking" in c]
    top = scored[0]
    score = top["ranking"]["score"]
    lead = score - scored[1]["ranking"]["score"] if len(scored) > 1 else None
    top["ranking"].update(lead=lead, threshold=MIN_SCORE, required_lead=MIN_LEAD)
    # An unscored alternative is unresolved, not evidence for a unique winner.
    ranking = top["ranking"]
    if len(scored) != len(items):
        ranking["decision"] = "unresolved-alternative"
        return
    if score < MIN_SCORE:
        ranking["decision"] = "insufficient-support"
        return
    if lead is not None and lead < MIN_LEAD:
        ranking["decision"] = "small-margin"
        return
    if ranking["edit_cost"] > 10 and ranking["distinct_cue_sets"] < 2:
        alternatives = closer_terms(raw, transfer)
        if alternatives:
            ranking.update(decision="closer-spelling", closer=alternatives[:3])
            return
    ranking["decision"] = "suggest"
    top["basis"] = "adaptive"
    row.update(status="suggestion", basis="adaptive", value=top["word"])
