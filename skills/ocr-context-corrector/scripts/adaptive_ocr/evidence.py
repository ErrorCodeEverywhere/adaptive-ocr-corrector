"""Optional conservative English project decisions from source and feedback evidence."""
from collections import defaultdict
from difflib import SequenceMatcher
import re

from .safeguards import changes_meaning, lexicon
from .sources import compact
from .transfer import replace_once


_TOKEN = re.compile(r"[A-Za-z]{3,40}")
_BREAK = re.compile(r"[\r\n\t.!?;|]")
_SKIP = frozenset("the and for that this with from into using have will your are was were".split())


def _rule(raw, target):
    """One directed substitution or one omission with both neighboring anchors."""
    if not (_TOKEN.fullmatch(raw) and _TOKEN.fullmatch(target)):
        return None
    diff = [op for op in SequenceMatcher(None, raw, target, autojunk=False).get_opcodes()
            if op[0] != "equal"]
    if len(diff) != 1:
        return None
    kind, i, j, k, end = diff[0]
    if kind == "replace" and max(j-i, end-k) <= 2 and min(j-i, end-k) == 1:
        return raw[i:j], target[k:end]
    if kind == "insert" and end-k == 1 and 0 < i < len(raw):
        return raw[i-1:i+1], target[k-1:end+1]
    if kind == "delete" and j-i == 1 and 0 < i and j < len(raw):
        return raw[i-1:j+1], target[k-1:k+1]
    return None


def _hints(tags):
    return frozenset(s.casefold() for s in tags if _TOKEN.fullmatch(s)) - _SKIP


def _nearby(left, right):
    left = _BREAK.split(left)[-1]
    right = _BREAK.split(right)[0]
    return _hints(_TOKEN.findall(left)[-4:] + _TOKEN.findall(right)[:4])


class ContextEvidence:
    """Isolate cues per observation. Do not pool unrelated hints into a new vote."""
    def __init__(self, sources, events):
        self.files = defaultdict(set)
        self.contexts = defaultdict(set)
        self.spellings = defaultdict(set)
        self.confirmed = defaultdict(list)
        self.keeps = defaultdict(set)
        support = defaultdict(set)
        for path, entries in sources.items():
            for word, cues in entries.items():
                if _TOKEN.fullmatch(word):
                    self.files[word].add(path)
                    self.contexts[word].add(_hints(cues))
                    self.spellings[word.casefold()].add(word)
        for r in events:
            raw, actual = r["raw"], r["actual"]
            if not (_TOKEN.fullmatch(raw) and _TOKEN.fullmatch(actual)):
                continue
            a, b = raw.casefold(), actual.casefold()
            # Short cue words may still protect a literal label.
            hints = frozenset(t.casefold() for t in r["cues"])
            if a == b:
                self.keeps[a].add(hints)
                continue
            self.confirmed[a].append((actual, _hints(hints)))
            self.spellings[b].add(actual)
            pair = _rule(a, b)
            if pair is not None:
                support[pair].add(b)
        self.rules = {pair: frozenset(words) for pair,words in support.items() if len(words)>=2}
        self.lookup = defaultdict(list)
        for a,b in self.rules:
            self.lookup[a[0]].append((a,b))
        self.english = lexicon()

    def targets(self, raw):
        if len(raw) < 5 or len(raw) > 40 or not raw.isascii() or not raw.isalpha():
            return {}
        matches = {}
        for initial in set(raw):
            for a,b in self.lookup.get(initial, ()):
                if a not in raw:
                    continue
                for value in replace_once(raw, a, b):
                    if value in self.spellings:
                        for target in self.spellings[value]:
                            if target in self.files:
                                matches[target] = (a,b)
        return matches

    def decide(self, raw, left, right, transfer):
        """A known source spelling and an explicit matching keep outrank all changes."""
        key = raw.casefold()
        if key in self.spellings:
            return ("keep",)
        if len(key) > 40:
            return None
        context = _nearby(left, right)
        if key in self.keeps:
            before = _BREAK.split(left)[-1]
            after = _BREAK.split(right)[0]
            local = " ".join((before+" "+after).casefold().split())
            for hints in self.keeps[key]:
                if any(re.search(r"(?<!\w)"+re.escape(h)+r"(?!\w)",local) for h in hints):
                    return ("keep",)
        relevant = defaultdict(list)
        for word,hints in self.confirmed.get(key, ()):
            hits = context & hints
            if hits:
                relevant[word].append(hits)
        if len(relevant) > 1:
            return ("conflict",tuple(sorted(relevant)),"conflicting-confirmations")
        candidates = {}
        if relevant:
            target, votes = next(iter(relevant.items()))
            hits = max(votes, key=lambda x:(len(x), sorted(x)))
            evidence = max((context & hints for hints in self.contexts.get(target, ())),
                           key=lambda x:(len(x), sorted(x)), default=frozenset())
            if len(hits) < 2 and len(evidence) < 2 and len(votes) < 2:
                return ("conflict",(target,),"weak-repeat")
            candidates[target] = ("context-repeat",hits | evidence)
        elif transfer and key not in self.confirmed:
            for word, pair in self.targets(key).items():
                # Support must come from other target words. Never count a
                # duplicated frame or the candidate's own corrections as transfer.
                if len(self.rules[pair] - {word.casefold()}) < 2:
                    continue
                for hints in sorted(self.contexts[word],key=lambda x:sorted(x)):
                    hits = context & hints
                    if len(hits) >= 2:
                        candidates[word] = ("context-transfer",hits)
                        break
                    if hits:
                        candidates.setdefault(word,("weak-transfer",hits))
        if not candidates:
            if key in self.keeps or key in self.confirmed:
                return ("keep",)
            return None
        matched = {k:v for k,v in candidates.items() if v[0]!="weak-transfer"}
        if len(matched)!=1:
            reason = "ambiguous-transfer" if matched else "weak-context"
            return ("conflict",tuple(sorted(candidates)),reason)
        target,(basis,hits) = next(iter(matched.items()))
        if (not raw.islower() or not target.islower() or key in self.english
                or changes_meaning(key,target.casefold()) or len(key)<4
                or (left and left[-1] in "/\\_.@#-") or (right and right[0] in "(@/_-")):
            return ("conflict",(target,),"preserve-spelling")
        return ("edit",target,basis,tuple(sorted(hits)),tuple(sorted(self.files.get(target,()))))
