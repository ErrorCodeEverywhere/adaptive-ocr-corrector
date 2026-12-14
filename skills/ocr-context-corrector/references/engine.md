# OCR confidence and independent histories

## Choose a profile

Use a stable engine key supplied by the caller, such as `tesseract-eng`. Pass the same `--project papers --engine tesseract-eng` to the helper for review, recording, feedback, inspection and retraction. In Python, open `Corrector("papers", db_path, engine="tesseract-eng")`. Each combination has its own terms, anchors, occurrence IDs and learned patterns. Built-in examples are shared. The key selects a profile. It never starts an OCR engine.

Omitting the key selects the original project history. There is no automatic import or inference of an engine profile. If you switch engines, add the terms you trust to the new profile and confirm its own observations. Use separate database files when testing with older clients. Profile names separate learning within the application and provide no access control.

## Read the scores

* Use a real score for the original word or field. Omit missing evidence. A page average, the assistant's estimate or the proposed replacement's score cannot stand in for a word score.
* Supply `ocr_confidence` on 0–1 and optionally `char_confidences` in original Unicode code point order, including any spaces. Use `null` for unknown positions. Skip the vector when alignment is uncertain. For Tesseract's 0–100 scale, use `tesseract_confidence` in Python. It maps -1 to missing.
* In a passage pass `ocr_tokens`, for example `[{"start":1,"raw":"cen","ocr_confidence":0.96}]` for `(cen) size`. Offsets start at zero after stripping edge punctuation from each token. The helper checks spelling, offsets and duplicates. It does not use word scores to decide spaces or line wraps.

## Interpret a decision

The helper compares the original with the candidate. It uses the lowest character score at changed positions, including the adjacent characters for an insertion. If any required position is unknown, it skips the character signal. The word score still counts if available.

When all available signals are at least 0.90, a proposed change goes to review. In fields, read `ocr_evidence.proposed` and `proposed_basis`. In passages, look for `applied=false` and `ocr_evidence.action="hold"`. Check the image before accepting the candidate. A high score can also mask a genuine error.

When all available signals are at most 0.35, an eligible [adaptive candidate](ranking.md) gets one extra point. Conflicting signals leave the original ranking in place. Protection and ambiguity checks still apply. Missing scores preserve the earlier behavior. These cutoffs are heuristics. Check them against verified samples from your engine.

The recognition scores are used for this request only. Recording a held word stores the unchanged reading as pending. A score or a suggestion never counts as feedback. Confirm the actual spelling with the user or a clear image, including cases where the original was right. Use the occurrence ID to revise or retract a confirmation.
