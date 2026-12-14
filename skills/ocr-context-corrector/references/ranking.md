# Adaptive candidate ranking

A single remaining spelling can still be wrong. In word mode, this pass looks again at unresolved shape candidates after literal checks and before optional vector comparison. It never generates a new target. It runs locally without a model.

## What counts as evidence

Only unknown alphabetic ASCII readings with a nearby content word are eligible. Known words, protected fields, codes, title lookups, exclusions and conflicting direct evidence bypass the pass. The reading must contain an unfamiliar three-character sequence, counting word boundaries. The candidate must be in the supplied vocabulary, have at least five letters and satisfy the bounded edit check. A prior confirmation or a repeated pattern across different target words is required.

Each eligible candidate receives the following points.

| Input | Points | Interpretation |
| --- | ---: | --- |
| Shape support | 0–4 | Number of distinct targets supporting the same learned pattern, capped at four |
| Direct feedback | 0–4 | Two per distinct confirmed cue set for this reading and target, capped at four |
| Spelling similarity | 2–3 | Three for a weighted edit cost up to 10, two up to 20 |
| Vocabulary | 0–1 | One when the term has at least two configured cues |
| Local text | 1–2 | One or two distinct nearby fragments after filtering |
| [OCR evidence](engine.md) | 0–1 | One when the available scores all indicate a weak reading |

Local text points count how much context is available. They do not measure its meaning. Scores are heuristics, not probabilities. Replaying the same feedback ID does not increase support.

## Reasons for review

The top score must reach 7. With multiple candidates the best must lead by at least 3. An unscored alternative, close scores or contradictory feedback can block a change. For a cost above 10 with fewer than two confirmed cue sets, the helper looks for closer project spellings, including those that the shape rules missed. A closer match blocks the suggestion. It never replaces the original automatically.

Look for `ranking` on a candidate to inspect its breakdown, score, lead and decision. A null lead means there was no second scored option. A suggestion with `basis="adaptive"` is low confidence. `correct_text()` leaves it unapplied unless you deliberately set the minimum to low. For field results, inspect the status, basis and original before accepting any replacement.

## Guard against a real-word mistake

In a deliberately constructed sentence, an ecology profile suggested `large` for the valid word `urge` in “A sudden urge to leave.” The default passage threshold preserved the sentence. If the source confirms the original, record it as the correct value to block the inference. Protect exact quotations and use separate project keys for different domains.

Use `Corrector("project", adaptive=False)`, `run(..., adaptive=False)` or the CLI flag `--no-adaptive` for the preceding behavior. The optional E5 stage is independent and stays off unless explicitly requested. No score change writes a training label.
