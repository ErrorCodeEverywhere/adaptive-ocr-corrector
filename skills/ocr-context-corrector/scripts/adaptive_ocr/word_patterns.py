"""Transfer a verified OCR edit across words within one cue and project."""
from collections import defaultdict
import re

from .safeguards import lexicon, changes_meaning
from .semantic import STOP
from .transfer import cue_hits


def edit(a, b):
    """Return one local operation, never a chain of changes."""
    start = 0
    while start < min(len(a), len(b)) and a[start] == b[start]:
        start += 1
    end = 0
    while end < min(len(a), len(b)) - start and a[-end-1] == b[-end-1]:
        end += 1
    x, y = a[start:len(a)-end], b[start:len(b)-end]
    if not x and len(y) == 1 and start and a[start-1] == y:
        return "double", y, y+y
    kind = {(1, 1): "substitute", (0, 1): "missing",
            (1, 2): "merged", (2, 1): "split"}.get((len(x), len(y)))
    if kind:
        return kind, x, y


class WordPatterns:
    """No persistent derived data. Rebuild from the active feedback snapshot."""

    def __init__(self, terms, history, transfer):
        self.terms = terms
        self.transfer = transfer
        self.rules = defaultdict(lambda: defaultdict(set))
        self.pool = None
        for raw, actual, hints in history:
            a, b = raw.casefold(), actual.casefold()
            if (not re.fullmatch("[a-z]{5,40}", a) or not re.fullmatch("[a-z]{6,40}", b)
                    or a == b or a in transfer.known or a in lexicon()
                    or len(transfer.targets[a]) != 1 or changes_meaning(a, b)):
                continue
            op = edit(a, b)
            if op:
                for cue in hints:
                    if len(cue) >= 4 and cue not in STOP and cue not in (a, b):
                        self.rules[cue][op].add(b)

    def nearby_terms(self, form):
        # Index by length and boundary letters. At least one end must survive one edit.
        if self.pool is None:
            self.pool = defaultdict(set)
            for word in self.terms:
                w = word.casefold()
                if re.fullmatch("[a-z]{6,40}", w):
                    self.pool[len(w), "left", w[:2]].add(word)
                    self.pool[len(w), "right", w[-2:]].add(word)
        options = set()
        for size in range(len(form)-1, len(form)+2):
            options.update(self.pool.get((size, "left", form[:2]), ()))
            options.update(self.pool.get((size, "right", form[-2:]), ()))
        return options

    def suggest(self, row, text, closed_catalog):
        if (not self.rules or row["status"] != "review" or row["candidates"] or not text):
            return
        raw = row["raw"]
        a = raw.casefold()
        if (not raw.isascii() or not raw.isalpha() or not 5 <= len(a) <= 39
                or a in self.transfer.known or a in self.transfer.targets or a in lexicon()):
            return
        cues = cue_hits(text, self.rules)
        if not cues:
            return
        # The wider fallback needs a unique entry in the user's own dictionary.
        options = {}
        for word in self.nearby_terms(a):
            spec = self.terms[word]
            op = edit(a, word.casefold())
            if op and cue_hits(text, spec["cues"]):
                options[word] = op
        if options and not closed_catalog:
            # A nearby proper name may be correct even when absent from the project.
            return
        if len(options) > 1:
            return
        # Without a project entry, only restore an observed missing double
        # in a lowercase English word. Never manufacture a new proper name.
        lexical = not options
        if lexical:
            if len(raw) < 6 or not raw.islower():
                return
            for i, ch in enumerate(a):
                b = a[:i] + ch + a[i:]
                if b in lexicon():
                    options[b] = ("double", ch, ch+ch)
            if len(options) != 1:
                return
        word, op = next(iter(options.items()))
        b = word.casefold()
        if b in self.transfer.targets or changes_meaning(a, b):
            return
        if lexical:
            if b in self.transfer.known:
                return
        else:
            spec = self.terms[word]
            blocked = spec.get("exclude", ())
            if cue_hits(text, blocked) or self.transfer.equivalent(blocked, text):
                return
            cues &= set(spec["cues"])
        matches, support = [], set()
        for cue in sorted(cues):
            rules = self.rules[cue]
            same = rules.get(op, set()) - {b}
            family = {w for key, words in rules.items() if key[0] == op[0]
                      for w in words if w != b}
            if same and op[0] == "double":
                evidence = same
            elif not lexical and len(b) >= 7 and len(family) >= 3:
                evidence = family
            else:
                continue
            matches.append(cue)
            support.update(evidence)
        if matches:
            row["candidates"].append(dict(word=word, matched=matches, confirmations=0,
                excluded_by=[], basis="cross-word", distinct_terms=len(support),
                operation=op[0], dictionary="english" if lexical else "project"))
            row.update(value=word, status="suggestion", basis="cross-word")
