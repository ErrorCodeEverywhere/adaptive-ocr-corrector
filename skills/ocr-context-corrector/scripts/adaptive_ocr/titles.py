"""Conservative matching of composite labels in a supplied, closed vocabulary."""

from collections import Counter, defaultdict
from difflib import SequenceMatcher
from unicodedata import combining, name, normalize
import re


def contains(text, phrase):
    """Compare already case-folded cues without matching inside an ASCII word."""
    if phrase.isascii():
        return re.search(r"(?<![a-z0-9_])" + re.escape(phrase) + r"(?![a-z0-9_])", text) is not None
    return phrase in text


def substitutions(got, wanted):
    """Use isolated replacements. Never split a longer edit into guessed pairs."""
    for tag, i, j, a, b in SequenceMatcher(None, got, wanted, autojunk=False).get_opcodes():
        if tag == "replace" and j - i == b - a == 1 and got[i].casefold() != wanted[a].casefold():
            yield got[i], wanted[a]


def confirmed_rules(evidence):
    alternatives = defaultdict(set)
    for a, b in evidence:
        alternatives[a].add(b)
    return {pair: len(words) for pair, words in evidence.items()
            if len(words) >= 2 and len(alternatives[pair[0]]) == 1}


def compact(value):
    return "".join(value.split()).casefold()


def latin(c):
    return name(c, "").startswith("LATIN ")


def han(c):
    return name(c, "").startswith("CJK UNIFIED IDEOGRAPH-")


def bare(c):
    return "".join(x for x in normalize("NFD", c) if not combining(x))


def distance(source, target, rules=()):
    """Edit cost in tenths. A low cost is evidence of similarity, not probability."""
    if source == target:
        return 0
    prev = list(range(0, 10 * (len(target) + 1), 10))
    for i, a in enumerate(source, 1):
        row = [10 * i]
        for j, b in enumerate(target, 1):
            if a == b:
                cost = 0
            elif (a, b) in rules:
                cost = 1
            elif {a, b} == {"i", "l"} or (latin(a) and latin(b) and bare(a) == bare(b)):
                cost = 3
            else:
                cost = 10
            row.append(min(prev[j] + 10, row[-1] + 10, prev[j - 1] + cost))
        prev = row
    return prev[-1]


def split_observation(raw, marker):
    """Find boundaries without using the expected reading."""
    if not marker:
        words = raw.split()
        if len(words) >= 2:
            return compact(words[0]), compact("".join(words[1:])), "space"
        return None
    value = compact(raw)
    if value.count(marker) > 1:
        return None
    if value.count(marker) == 1:
        left, right = value.split(marker)
        return left, right, "marker"
    # A damaged repeated middle token must have a unique best span.
    if len(marker) >= 4 and len(value) >= len(marker) + 2:
        spans = []
        for width in (len(marker), len(marker) - 1, len(marker) + 1):
            for start in range(1, len(value) - width):
                part = value[start:start + width]
                if len(set(part) & set(marker)) < 2:
                    continue
                cost = distance(part, marker)
                if cost <= 10:
                    # Prefer a punctuation substitution to leaving that noise on
                    # the neighboring word. Do not break genuine letter ties.
                    penalty = int(not part[-1].isalnum() and width == len(marker))
                    spans.append((cost - penalty, start, start + width))
        spans.sort()
        if spans and (len(spans) == 1 or spans[0][0] < spans[1][0]):
            _, start, end = spans[0]
            return value[:start], value[end:], "damaged-marker"
    # Mixed-script OCR can interleave lines. Restrict this fallback to Latin
    # heads with Han tails and check both against the vocabulary below.
    left = "".join(c for c in value if latin(c))
    right = "".join(c for c in value if han(c))
    if len(left) >= 3 and len(right) >= 2 and len(value) - len(left) - len(right) <= 2:
        return left, right, "script"
    return None


def budget(word):
    return min(24, max(4, len(word) * 4))


class TitleIndex:
    def __init__(self, titles, history):
        self.exact = defaultdict(set)
        parsed = {}
        interior = Counter()
        for title in sorted(set(titles)):
            words = title.casefold().split()
            self.exact[compact(title)].add(title)
            parsed[title] = words
            interior.update(dict.fromkeys(words[1:-1], 1))
        # Prefer the most frequent interior word only if it spans a majority.
        self.marker = ""
        if interior:
            top, count = interior.most_common(1)[0]
            if count > len(parsed) / 2 and count >= 2:
                self.marker = top
        self.entries = {}
        for title, words in parsed.items():
            if self.marker:
                if words.count(self.marker) != 1:
                    continue
                middle = words.index(self.marker)
                head, tail = "".join(words[:middle]), "".join(words[middle + 1:])
            else:
                head, tail = words[0], "".join(words[1:])
            if head and tail:
                self.entries[title] = (head, tail)
        self.heads = {h for h, _ in self.entries.values()}
        self.tails = {t for _, t in self.entries.values()}
        self.direct = defaultdict(list)
        self.aliases = defaultdict(set)
        evidence = defaultdict(set)
        for raw, actual, tags in history:
            self.direct[compact(raw)].append((compact(actual), tags))
            targets = self.exact.get(compact(actual), set())
            if len(targets) != 1 or compact(raw) == compact(actual):
                continue
            parts = self.entries.get(next(iter(targets)))
            obs = split_observation(raw, self.marker)
            if not parts or not obs:
                continue
            for role, (got, wanted) in enumerate(zip(obs[:2], parts)):
                if got == wanted or min(len(got), len(wanted)) < 2:
                    continue
                if distance(got, wanted) > min(24, 5 * len(wanted)):
                    continue
                # Learn a bounded part alias. Never learn a clipped one-letter suffix.
                self.aliases[role, got].add(wanted)
                for pair in substitutions(got, wanted):
                    evidence[pair].add(wanted)
        self.rules = confirmed_rules(evidence)

    def part_cost(self, role, observed, expected):
        if observed == expected:
            return 0
        aliases = self.aliases.get((role, observed))
        if aliases == {expected}:
            return 1
        return distance(observed, expected, self.rules)

    def review(self, row, text):
        """Record a separate proposed catalog value, keeping raw text unchanged."""
        if row["status"] == "protected":
            row["basis"] = "protected"
            return
        raw = row["raw"]
        key = compact(raw)
        row.update(status="review", value=raw, candidates=[], basis="insufficient")
        exact = self.exact.get(key)
        if exact:
            row.update(status="keep" if len(exact) == 1 else "review",
                       basis="exact" if len(exact) == 1 else "collision")
            return
        labels = {word for word, tags in self.direct.get(key, ()) if any(contains(text, x) for x in tags)}
        if labels:
            targets = self.exact.get(next(iter(labels)), set())
            if len(labels) == 1 and len(targets) == 1:
                row.update(status="suggestion", value=next(iter(targets)), basis="confirmed")
            else:
                row["basis"] = "feedback-conflict"
            return
        parts = split_observation(raw, self.marker)
        if not parts:
            return
        left, right, split = parts
        row["split"] = split
        if not left or not right:
            return
        for role, piece in enumerate((left, right)):
            if len(self.aliases.get((role, piece), ())) > 1:
                row["basis"] = "part-conflict"
                return
        # Never silently replace a known head or tail to invent a valid combination.
        costs = {}
        ranked = []
        for title, (head, tail) in self.entries.items():
            if (left in self.heads and left != head) or (right in self.tails and right != tail):
                continue
            if split == "script" and (not all(map(latin, head)) or not all(map(han, tail))):
                continue
            if abs(len(left) - len(head)) > 2 or abs(len(right) - len(tail)) > 2:
                continue
            if (0, head) not in costs:
                costs[0, head] = self.part_cost(0, left, head)
            a = costs[0, head]
            if a > budget(head) + 5:
                continue
            if (1, tail) not in costs:
                costs[1, tail] = self.part_cost(1, right, tail)
            b = costs[1, tail]
            if b <= budget(tail) + 5:
                ranked.append((a + b, title, a, b))
        ranked.sort()
        row["candidates"] = [{"word": title, "cost": n, "parts": [a, b]} for n, title, a, b in ranked[:5]]
        if not ranked:
            return
        total, title, a, b = ranked[0]
        head, tail = self.entries[title]
        if a > budget(head) or b > budget(tail):
            return
        if len(ranked) > 1 and ranked[1][0] - total < 5:
            row["basis"] = "ambiguous"
            return
        if len(self.exact[compact(title)]) != 1:
            row["basis"] = "collision"
            return
        # With no reliable delimiter, require one nearly intact part.
        if split == "script" and min(a, b) > 3:
            return
        if min(a, b) > 3 and total > 20:
            return
        if any(len(x) < 2 and x != y for x, y in ((left, head), (right, tail))):
            return
        adapted = a < distance(left, head) or b < distance(right, tail)
        row.update(status="suggestion", value=title, basis="learned-part" if adapted else "structure")
