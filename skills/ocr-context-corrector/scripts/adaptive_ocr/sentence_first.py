"""Experimental, read-only sentence review for spaced English words."""
from collections import defaultdict
from dataclasses import dataclass
import re

from .safeguards import (block_risk, boundary, changes_meaning, lexicon, risk_level,
                        split_word)
from .context import is_protected
from .engine import assess, read_scores
from .match_fields import check_keys, require_text
from .titles import contains, distance
from .semantic import STOP

COMMON = STOP | set("about after among before between being could during each other their these those than very also have should using which where would such results".split())
WORD = re.compile("[a-z]{3,32}")


@dataclass(frozen=True)
class Reading:
    raw: str
    text: str
    status: str
    basis: str
    evidence: dict = None


def deletions(word):
    for i in range(len(word)):
        yield word[:i] + word[i+1:]


def spelling(raw, target):
    if raw.isupper():
        return target.upper()
    if raw.istitle():
        return target.capitalize()
    return target


class SentenceReviewer:
    """Snapshot one verified profile. Rebuild after learning or retracting labels."""
    def __init__(self, profile, predictor=None, *, checked=(0, 0), phrases=()):
        self.phrases = set()
        for phrase in phrases:
            if not isinstance(phrase, str) or not re.fullmatch(r"[A-Za-z]+ [A-Za-z]+", phrase):
                raise ValueError("Expected a two-word phrase")
            self.phrases.add(tuple(phrase.casefold().split()))
        self.english = lexicon()
        self.margin = risk_level(*checked)
        self.checked = checked
        self.predictor = predictor
        self.known = set()
        self.excluded = {}
        self.confirmed = defaultdict(set)
        self.feedback_cues = defaultdict(list)
        self.variant = set()
        self.cues = defaultdict(int)
        self.forms = defaultdict(int)
        self.labels = []
        self.numbers = {}
        self.collisions = set()
        for word, spec in profile["terms"].items():
            key = word.casefold()
            self.known.add(key)
            if not WORD.fullmatch(key):
                continue
            if key in self.numbers:
                self.collisions.add(key)
                continue
            bit = 1 << len(self.labels)
            self.numbers[key] = bit
            self.labels.append(key)
            self.excluded[key] = spec.get("exclude", [])
            for clue in spec["cues"]:
                if clue not in COMMON:
                    self.cues[clue] |= bit
            for form in spec.get("variants", ()):
                form = form.casefold()
                self.forms[form] |= bit
                self.variant.add((form, key))
            for cut in deletions(key):
                self.forms[cut] |= bit
            self.forms[key] |= bit
        self.variant_sources = {form for form, key in self.variant if key != form}
        for event in profile["feedback"]:
            word, target = event["raw"].casefold(), event["actual"].casefold()
            self.known.add(target)
            self.confirmed[word].add(target)
            self.feedback_cues[word].append(set(event["cues"]))
            bit = self.numbers.get(target, 0)
            if bit:
                self.forms[word] |= bit
                for cue in event["cues"]:
                    if cue not in COMMON:
                        self.cues[cue] |= bit
        # Repeated loss of a leading function word suggests missing whitespace.
        prefix_examples = defaultdict(set)
        for word, targets in self.confirmed.items():
            if len(targets) != 1:
                continue
            target = next(iter(targets))
            if word.endswith(target) and len(target) >= 3 and word != target:
                prefix_examples[word[:-len(target)]].add(target)
        self.learned_prefixes = {p for p, terms in prefix_examples.items() if len(terms) >= 3}
        self.calls = 0

    def review(self, blocks, *, selected=None):
        """Each block contains dicts with raw, optional scores, protected and end."""
        results = []
        for block in blocks:
            fields = []
            for field in block:
                check_keys(field, {"raw", "ocr_confidence", "char_confidences", "protected", "end", "line_break"})
                raw = require_text(field.get("raw"), "raw")
                if any(type(field.get(k, False)) is not bool for k in ("protected", "end", "line_break")):
                    raise ValueError("protected, end and line_break must be boolean")
                if any(c.isspace() for c in raw):
                    raise ValueError("Expected one OCR token")
                scores = read_scores(raw, field) if "ocr_confidence" in field or "char_confidences" in field else None
                blocked = field.get("protected") or is_protected(raw)
                if not blocked:
                    fields.append((raw, raw.casefold(), scores))
                if blocked or field.get("end") or raw.endswith((".", "?", "!", ";")):
                    results.extend(self._segment(fields, selected, len(results)))
                    fields = []
                    if blocked:
                        results.append(Reading(raw, raw, "protected", "protected"))
            results.extend(self._segment(fields, selected, len(results)))
        return results

    def _familiar(self, word):
        return False

    def _segment(self, fields, selected=None, start=0):
        words = [w for _, w, _ in fields]
        noisy = block_risk(fields, self.known, self.english)
        # Prefix/suffix unions predict the vocabulary with the current word hidden.
        suffix = [0] * (len(words) + 1)
        for i in range(len(words)-1, -1, -1):
            suffix[i] = suffix[i+1] | self.cues.get(words[i], 0)
        prefix = 0
        for i, (raw, word, scores) in enumerate(fields):
            pool = prefix | suffix[i+1]
            prefix |= self.cues.get(word, 0)
            if selected is not None and start+i not in selected:
                yield Reading(raw, raw, "review", "skipped")
                continue
            verified = self.confirmed.get(word, ())
            if boundary(fields, i):
                joined = fields[i-1][0][:-1] + raw
                ok = joined.casefold() in self.english or joined.casefold() in self.known
                yield Reading(raw, raw, "review", "word-boundary", {"joined": joined if ok else None})
                continue
            if (word in verified or len(verified) > 1 or word in COMMON
                    or not raw.isascii() or not WORD.fullmatch(word)
                    or not (raw.islower() or raw.isupper() or raw.istitle())
                    or (word in self.known and word not in self.variant_sources and not verified)):
                yield Reading(raw, raw, "keep" if word in self.known else "review", "guard")
                continue
            if word not in self.variant_sources:
                split = split_word(raw, self.known, self.english, self.learned_prefixes, self.phrases)
                if split:
                    leading, rest = split.casefold().split()
                    # A cue-matched confirmation always wins. With only an unrelated
                    # suffix label, prefer restoring space to deleting visible letters.
                    same_context = any(tags.intersection(words[:i] + words[i+1:])
                                       for tags in self.feedback_cues.get(word, ()))
                    if not verified or (not same_context and leading in self.learned_prefixes
                                        and verified == {rest}):
                        yield Reading(raw, split, "suggestion", "missing-space", {"parts":split.split()})
                        continue
            score, chars = scores or (None, None)
            uncertain = self.predictor and score is not None and score <= .60
            if self._familiar(word) or (word in self.english and word not in self.variant_sources and not uncertain):
                yield Reading(raw, raw, "review", "familiar")
                continue
            if score is not None and score >= .90 and (not chars or all(c is None or c >= .90 for c in chars)):
                yield Reading(raw, raw, "review", "strong-reading")
                continue
            weak = ((score is not None and score < .85)
                    or (chars and any(c is not None and c <= .35 for c in chars)))
            broad = bool(noisy or weak)
            local = self._fast(word, pool, words, i)
            if self.predictor is None:
                choice = local
            elif len(words) >= 4 and (broad or word in self.variant_sources or local):
                self.calls += 1
                choice = self._compare(word, words[:i], words[i+1:], local, broad,
                                       score is not None and score < .90)
            else:
                choice = None
            if not choice:
                yield Reading(raw, raw, "review", "insufficient")
                continue
            target, evidence = choice
            context = " ".join(words[:i] + words[i+1:])
            if (target in self.collisions or (verified and target not in verified)
                    or any(contains(context, cue) for cue in self.excluded.get(target, ()))):
                yield Reading(raw, raw, "review", "conflict")
                continue
            reason = changes_meaning(word, target)
            if reason:
                yield Reading(raw, raw, "review", reason, {"proposed": target})
                continue
            replacement = spelling(raw, target)
            signals = assess(raw, replacement, scores)
            evidence["proposed"] = replacement
            if signals:
                evidence["ocr"] = signals
                if signals["action"] == "hold":
                    yield Reading(raw, raw, "review", "ocr-veto", evidence)
                    continue
            yield Reading(raw, replacement, "suggestion", "masked" if self.predictor else "context", evidence)

    def _fast(self, word, pool, words, i):
        if not pool:
            return None
        shapes = self.forms.get(word, 0)
        for cut in deletions(word):
            shapes |= self.forms.get(cut, 0)
        shortlist = shapes & pool
        acceptable = []
        while shortlist:
            bit = shortlist & -shortlist
            shortlist ^= bit
            target = self.labels[bit.bit_length()-1]
            if word == target:
                return None
            cost = distance(word, target)
            declared = (word, target) in self.variant or target in self.confirmed.get(word, ())
            if cost > 10 and not declared:
                continue
            hits = {s for j, s in enumerate(words) if j != i and self.cues.get(s, 0) & bit}
            close = any(j != i and abs(j-i) <= 2 and s in hits for j, s in enumerate(words))
            if not declared and (min(len(word), len(target)) < 4 or word in self.known):
                continue
            if not (close or len(hits) >= 2 or (declared and len(word) >= 5)):
                continue
            acceptable.append((target, {"cues": sorted(hits), "cost": cost, "near": close}))
        return acceptable[0] if len(acceptable) == 1 else None

    def _compare(self, word, left, right, local, broad, weak_word):
        ranked = self.predictor.predict(left, right)
        pair = self._neural(word, ranked)
        scorer = getattr(self.predictor, "score_word", None)
        # A weak engine reading permits masking every piece at the same time.
        # Otherwise retain character context to protect plausible longer words.
        if weak_word:
            scorer = getattr(self.predictor, "score_whole", scorer)
        if scorer is None:
            return pair
        # Include a plausible project term even when it needs multiple WordPieces.
        if local and local[0] not in self.predictor.known and not pair:
            other, details = local
            if not broad or details["cost"] > 10 or len(word) < 4:
                return None
            score = scorer(left, other, right)
            if score is None or score < .01:
                return None
            pair = other, dict(details, mask_rank=None, weight=score, source="multi-piece")
        if not pair:
            return None
        target, info = pair
        if changes_meaning(word, target):
            return pair
        if not broad and (info["weight"] < .10 or info["mask_rank"] not in (1, 2)):
            return None
        floor = .015 if weak_word and word in self.english else .003
        if info["weight"] < floor * self.margin:
            return None
        original = dict(ranked).get(word)
        if original is None:
            original = scorer(left, word, right)
        if original is None or info["weight"] < 4 * self.margin * original:
            return None
        info.update(original_weight=original, required_ratio=4*self.margin,
                    comparison="whole-word" if weak_word else "piecewise",
                    context="noisy-or-weak" if broad else "conservative")
        return target, info

    def _neural(self, word, ranked):
        # Keep common valid spellings unless the masked reading strongly dominates.
        observed = dict(ranked).get(word, 0)
        choices = []
        for rank, (target, weight) in enumerate(ranked, 1):
            if weight < .0005:
                break
            if (not WORD.fullmatch(target) or target == word or abs(len(target)-len(word)) > 2
                    or weight < 4 * observed):
                continue
            if min(len(word), len(target)) <= 4 and weight < .015:
                continue
            if word in self.predictor.known and (weight < .18 or rank > 2):
                continue
            cost = distance(word, target)
            if cost > (20 if min(len(word), len(target)) >= 5 else 10):
                continue
            if cost > 10 and (weight < .005 or word in self.predictor.known):
                continue
            choices.append((weight * (.1 if cost > 10 else 1), target,
                            {"mask_rank":rank, "weight":weight, "cost":cost, "original_weight":dict(ranked).get(word)}))
        choices.sort(reverse=True)
        if not choices or (len(choices) > 1 and choices[0][0] < 3 * choices[1][0]):
            return None
        return choices[0][1:]
