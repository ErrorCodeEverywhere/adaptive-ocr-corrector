"""Project-local OCR transfer. Build once per batch from confirmed labels only."""

from collections import defaultdict
from difflib import SequenceMatcher
import re

from .titles import contains


def spans(history):
    """Count short replacements and anchored omissions across distinct words."""
    evidence = defaultdict(set)
    for raw, actual, _ in history:
        a, b = raw.casefold(), actual.casefold()
        if not (a.isalpha() and b.isalpha() and 3 <= min(len(a), len(b)) <= 64
                and max(len(a), len(b)) <= 64):
            continue
        edits = [op for op in SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
                 if op[0] != "equal"]
        if len(edits) != 1:
            continue
        op, i, j, k, m = edits[0]
        if op == "replace" and max(j - i, m - k) == 2:
            evidence[a[i:j], b[k:m]].add(b)
        elif op == "insert" and m - k == 1 and 0 < i < len(a):
            # Include both flanking letters. Never fill an arbitrary gap.
            evidence[a[i-1:i+1], b[k-1:m+1]].add(b)
    return {pair: len(words) for pair, words in evidence.items() if len(words) >= 2}


def replace_once(word, source, replacement):
    start = word.find(source)
    while start >= 0:
        yield word[:start] + replacement + word[start + len(source):]
        start = word.find(source, start + 1)


def trigrams(word):
    padded = "^" + word + "$"
    return {padded[i:i+3] for i in range(len(word))}


class Transfer:
    """Derive project-specific aliases without training on model output."""

    def __init__(self, terms, history):
        self.known = {word.casefold() for word in terms}
        self.known.update(actual.casefold() for _, actual, _ in history)
        self.explicit = {(word, v.casefold()) for word, entry in terms.items()
                         for v in entry.get("variants", ())}
        self.deletions = None  # Lazily populated for one-edit competitor checks.
        self.term_forms = defaultdict(list)
        self.gaps = defaultdict(set)
        for word, spec in terms.items():
            target = word.casefold()
            self.term_forms[target].append(spec)
            if target.isascii() and target.isalpha() and 6 <= len(target) <= 40:
                self.gaps[target[:2], target[-2:]].add(word)
        self.grams = set()
        for word in self.known:
            self.grams.update(trigrams(word))
        # A shared nickname cannot select one of two meanings.
        owners = defaultdict(set)
        self.neighbors = defaultdict(set)
        for word, entry in terms.items():
            canonical = word.casefold()
            for alias in entry.get("aliases", ()):
                owners[alias].add(canonical)
            self.neighbors[canonical].update(entry["cues"])
        self.aliases = defaultdict(set)
        for alias, names in owners.items():
            if len(names) == 1 and alias not in self.known:
                self.aliases[next(iter(names))].add(alias)
        self.by_shape = defaultdict(dict)
        self.variants = defaultdict(set)
        self.rules = spans(history)
        self.repeats = defaultdict(set)
        self.targets = defaultdict(set)
        for raw, actual, hints in history:
            key = raw.casefold()
            self.targets[key].add(actual)
            self.repeats[key, actual].add(frozenset(hints))
        for word in terms:
            target = word.casefold()
            if not self.rules or not target.isalpha() or len(target) > 64:
                continue
            for (bad, good), support in self.rules.items():
                for raw in replace_once(target, good, bad):
                    if len(raw) >= 3:
                        self.by_shape[raw][word] = max(support, self.by_shape[raw].get(word, 0))
                        self.variants[word].add(raw)

    def extra(self, raw, text):
        if not text or raw in self.known:
            return {}
        choices = {word: "learned-span" for word in self.by_shape.get(raw, ())}
        # Both ends must agree. A visible gap alone cannot authorize a correction.
        damaged = re.fullmatch(r"([a-z]{2,})[•«»�*]{1,2}([a-z]{2,})", raw)
        if damaged and raw not in self.targets:
            start, end = damaged.groups()
            for word in self.gaps.get((start[:2], end[-2:]), ()):
                target = word.casefold()
                gap = len(target) - len(start) - len(end)
                if 1 <= gap <= 3 and target.startswith(start) and target.endswith(end):
                    choices[word] = "damaged-span"
        return choices

    def equivalent(self, hints, text):
        if not self.aliases:
            return set()
        return {alias for h in hints for alias in self.aliases.get(h, ()) if contains(text, alias)}

    def associated(self, raw, word, text):
        """Connect an observed error to a neighboring term through shared cues."""
        if not text or len(raw) < 5 or raw in self.known or not raw.isalpha():
            return set()
        if self.targets.get(raw, set()) - {word}:
            return set()
        shape = self.by_shape.get(raw, {})
        if not self.repeats.get((raw, word)) and not (len(shape) == 1 and shape.get(word, 0) >= 2):
            return set()
        if not trigrams(raw) - self.grams:
            return set()
        related = self.neighbors.get(word.casefold(), set())
        names = set(re.findall(r"[a-z]+", text)) - {raw, word.casefold()}
        links = set()
        for name in names:
            if len(name) >= 4:
                links.update(related & self.neighbors.get(name, set()))
        links = {cue for cue in links if len(cue) >= 4} - names
        return links if len(links) >= 2 else set()

    def corroborate(self, raw, word, text):
        """A repeated error needs a separate project word when its original cue is absent."""
        if (raw in self.known or not raw.isascii() or not raw.isalpha() or len(raw) < 4
                or len(word) < 5 or not text or not (trigrams(raw) - self.grams)):
            return set()
        targets = self.targets.get(raw, set())
        if targets and targets != {word}:
            return set()
        repeats = self.repeats.get((raw, word), ())
        patterns = self.by_shape.get(raw, {})
        if len(repeats) < 2 and not (len(raw) >= 5 and len(patterns) == 1
                                     and patterns.get(word, 0) >= 3):
            return set()
        return {token for token in re.findall(r"[a-z0-9_]+", text)
                if len(token) >= 4 and token != word.casefold() and token in self.known}


def cue_hits(text, hints):
    """Match English words in one pass. Retain the original rules for other cues."""
    tokens = set(re.findall(r"[a-z0-9_]+", text))
    return {hint for hint in hints
            if (hint in tokens if hint.isascii() and hint.isalnum() else contains(text, hint))}
