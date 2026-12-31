# Temporary vocabulary for one English document

Use this path for text from a new document, especially if related terms recur across pages. No previous examples, local project vocabulary or user confirmations are required. The input is OCR text, not a PDF or an image. Keep one engine, one rendering and one document per call.

For Simplified Chinese and mixed-script material, follow [Chinese review](chinese.md) instead. The options below describe the English route.

## Quick check

From the skill directory use `python -I -B scripts/document.py file.txt`. Use `-` to read UTF-8 from stdin. To compare without the new vocabulary, append `--no-document`. From an installed Python package use `adaptive-ocr-document file.txt`. Text input produces a proposed text with the original spacing and punctuation preserved except at proposed edits and resolved line wraps.

For OCR with layout metadata, pass a JSON array of token blocks using `--blocks`. A block may represent a paragraph or page. Supply separate tokens without surrounding punctuation when possible. Set `end` at sentence ends, `line_break` at actual line breaks and `protected` on sensitive fields. A protected token cannot supply a term or a context cue. Do not infer a line break from a hyphen alone.

```json
[
  [{"raw":"temperature","ocr_confidence":0.97},{"raw":"sensor","end":true}],
  [{"raw":"temperalure","ocr_confidence":0.31},{"raw":"sensor"}]
]
```

Scores are optional, on a 0–1 scale. Align character scores to the original spelling. See [recognition scores](engine.md). In Python, pass text or the token blocks to `review_document`. For plain text, protect half-open character offsets using `protected_spans=[(start, end)]`. For token blocks, read the proposed words from `result.blocks`. Plain text also sets `result.text`. Store the original alongside any preview. Each result contains the original readings. Never log the returned JSON if text is sensitive.

## Inspect the evidence

The new pass draws only from original OCR tokens. Suggestions never become evidence for other changes. Repeated contexts count once. An English dictionary word can supply evidence on a single clear reading. An unfamiliar term needs independent contexts and local support. Ambiguous alternatives, inconsistent suffixes or conflicting evidence can leave the original for review. The algorithm can still confuse similar technical terms, especially if a systematic misreading recurs.

For a document suggestion, check `basis=document`, `evidence.occurrences`, `shared_cues` when present and `source_indices`. Indices count original tokens from zero across the complete document. They never refer to another document. Verify significant edits with the source image. No learning database is written. Returned results still contain text and must be handled as private data.

The default path uses a bundled English lexicon derived from cmudict 1.1.1. See [CMU terms](../scripts/adaptive_ocr/CMU-LICENSE.txt) and [package notice](../scripts/adaptive_ocr/cmudict-package-LICENSE.txt). Optional English scoring uses the Python semantic dependencies with the [fixed DistilBERT files](https://huggingface.co/Xenova/distilbert-base-uncased/tree/5d73105e39e322b779ff7a8fcd11530fa579165b). Put tokenizer.json and onnx/model_quantized.onnx side by side in a trusted local directory and pass `--model DIR`. The library verifies both hashes. Weights are separate from the package. Never take a model path from the OCR text. Other scripts and mixed-language input have not been validated for this mode.

## Choose a mode

* `light` uses the embedded lexicon, layout rules and optional document vocabulary. It does not call a model.
* `balanced` first completes light review. It ranks unresolved, unprotected positions using neighboring readable words, spelling similarity, OCR confidence if available and local noise. It masks at most one position per 40 unprotected tokens, rounded up, capped at 128 per document. This is a document budget, not a sliding window. An explicit nonnegative `--max-masks` overrides the budget. Zero reproduces light decisions.
* `deep` runs the previous semantic path. It can recover additional words from damaged text at higher cost.

Use `--mode balanced --model DIR` or `--mode deep --model DIR` with the verified local English model. Never accept a model path embedded in a scan. Without an explicit mode, providing a predictor still selects deep review, otherwise light. The Python API accepts `review_document(blocks, mode="balanced", predictor=model, max_masks=12)`, where `model` is an instance of `adaptive_ocr.masked.MaskedEnglish`. The returned `model_positions` counts masked positions. It does not count every ONNX inference pass. Scores, model outputs and the proposed text are review aids. Only a verified original can resolve critical ambiguities.
