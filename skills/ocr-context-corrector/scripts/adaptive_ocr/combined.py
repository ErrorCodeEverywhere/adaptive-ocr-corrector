"""Read-only comparison with the word-first engine on a fixed project snapshot."""
import re
from .safeguards import changes_meaning, outcomes
from .sentence_first import SentenceReviewer, Reading

GAP = re.compile(r"[a-z]{2,}[•«»�*]{1,2}[a-z]{2,}")
ENDINGS = ("s", "es", "ed", "d", "ing", "ly")


class Combined(SentenceReviewer):
    """Review batches against one unmodified Corrector. Recreate after any write."""
    def __init__(self, corrector, predictor=None, *, phrases=()):
        super().__init__(corrector.inspect(), predictor, checked=outcomes(corrector), phrases=phrases)
        self.ocr = corrector
        self.possible = self.variant_sources | set(self.confirmed)

    def _neural(self, word, ranked):
        pair = super()._neural(word, ranked)
        if pair is None:
            return None
        target, info = pair
        if word in self.predictor.known and (word, target) not in self.variant:
            return None
        if info["cost"] > 10 and (info["weight"] < .025 or len(word) < 6):
            return None
        if info["weight"] < .003 or (len(word) <= 4 and info["weight"] < .07):
            return None
        return pair

    def _familiar(self, word):
        return self.predictor and word in self.predictor.known and word not in self.variant_sources

    def allow_extra(self, row, field):
        word, target = row.raw.casefold(), row.text.casefold()
        if (word in self.known and (word, target) not in self.variant
                or any(word == target + s or target == word + s for s in ENDINGS)):
            return False
        if row.basis == "masked":
            return True
        weight = field.get("ocr_confidence")
        return (weight is not None and weight <= .60 and len(word) >= 4
                and row.evidence["cost"] <= 10 and word not in self.confirmed)

    def review(self, blocks, *, selected=None):
        if not isinstance(blocks, (list, tuple)) or any(not isinstance(b, (list, tuple)) for b in blocks):
            raise ValueError("Expected a list of token lists")
        decisions = super().review(blocks, selected=selected)
        pending, slots = [], []
        k = 0
        for block in blocks:
            segment = []
            for field in block:
                raw = field['raw']
                if decisions[k].status != 'protected':
                    segment.append((k, field))
                if (decisions[k].status == 'protected' or field.get('end')
                        or raw.endswith(('.', '?', '!', ';')) or k+1 == len(decisions)):
                    self._queue(segment, decisions, pending, slots)
                    segment = []
                k += 1
            self._queue(segment, decisions, pending, slots)
        if pending:
            for i, base in zip(slots, self.ocr.correct_many(pending)):
                prior = decisions[i]
                if base.status == "suggestion":
                    reason = changes_meaning(base.raw.casefold(), base.text.casefold())
                    word = base.raw.casefold()
                    verified = self.confirmed.get(word, ())
                    if word in verified or len(verified) > 1:
                        reason = "verified-conflict"
                    elif (word in self.english and base.basis not in {"variant", "confirmed"}
                          and not (prior.status == "suggestion" and prior.text.casefold() == base.text.casefold())):
                        reason = reason or "valid-word"
                    if reason:
                        decisions[i] = Reading(base.raw, base.raw, "review", reason, {"proposed":base.text})
                    elif prior.status == "suggestion" and prior.text.casefold() != base.text.casefold():
                        decisions[i] = Reading(base.raw, base.raw, "review", "disagreement",
                                               {"sentence":prior.text, "word":base.text})
                    else:
                        decisions[i] = Reading(base.raw, base.text, base.status, base.basis,
                                               {"candidates":base.candidates, "ocr":base.ocr_evidence})
                elif base.status == "keep" and prior.status == "suggestion":
                    decisions[i] = Reading(base.raw, base.raw, "review", "disagreement",
                                           {"sentence":prior.text, "word":base.text})
                elif (base.status != "review" or base.basis == "ocr-veto"
                      or any(c["matched"] or c["excluded_by"] or c.get("shared") for c in base.candidates)):
                    decisions[i] = Reading(base.raw, base.raw, base.status, base.basis or "guard",
                                           base.ocr_evidence)
        return decisions

    def _queue(self, segment, decisions, pending, slots):
        for i, (index, field) in enumerate(segment):
            row = decisions[index]
            if row.basis in {"word-boundary", "missing-space", "skipped"}:
                continue
            if row.status == "suggestion" and not self.allow_extra(row, field):
                decisions[index] = Reading(row.raw, row.raw, "review", "deferred", row.evidence)
            if row.basis == "strong-reading":
                continue
            word = row.raw.casefold()
            if word not in self.possible and not GAP.fullmatch(word):
                continue
            data = {k: v for k, v in field.items() if k not in ("end", "line_break")}
            data["context"] = " ".join(segment[j][1]["raw"]
                                       for j in range(max(0, i-2), min(len(segment), i+3)) if i != j)
            pending.append(data)
            slots.append(index)
