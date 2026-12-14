# Active review

Use this workflow for a few independent checks across several OCR readings from one project and engine. It ranks questions using spelling similarity, repeated observations, project matches and possible character substitutions shared by different words. Priority is a relative score, not a probability. Even a unique dictionary neighbor may be wrong.

## Prepare the batch

Use a UTF-8 JSON array with distinct lowercase record IDs, the original OCR text and optional half-open `protected_spans` in Unicode character offsets. Keep IDs opaque. Never use a filename, a person's name or a secret as an ID. Mask sensitive terms and exact code identifiers before ranking. The built-in path and number filters cannot find every private value. Queue output includes nearby words and must remain private.

```json
[
  {"id":"a","text":"The folder is enpty."},
  {"id":"b","text":"The list is enpty. Code word","protected_spans":[19,28]}
]
```

From the Skill directory, run the following with the batch saved as `records.json`.

```sh
python scripts/active.py records.json --project docs --engine paddle --limit 5
```

The wheel installs `adaptive-ocr-active`. An optional `--root` imports a temporary glossary. Repeat `--source` to choose files under it. Use a trusted directory. With `--db`, the queue reads the vocabulary and confirmations already in that local database. Choose one of these two modes. A fresh database path can create an empty file.

## Check one answer

Use `record_id`, `start` and `end` to locate the original crop. Each question represents one raw spelling. The count describes its reach across records, not independent evidence. Different meanings may need separate projects. Never treat `proposed` as an answer key. For example, the general dictionary may flag a correct programming term.

Only save after authorization and an independent check. For a verified reading of `empty`, replace `ITEM_ID` with the opaque ID from that queue. Keep project, engine, batch and limit consistent. Avoid entering private text on the command line.

```sh
python scripts/active.py records.json --project docs --engine paddle --limit 5 --db review.sqlite --confirm ITEM_ID --actual empty --verified-by user
python scripts/active.py records.json --project docs --engine paddle --limit 5 --db review.sqlite
python scripts/active.py --project docs --engine paddle --db review.sqlite --retract ITEM_ID
```

Use `image` only for an independently legible source. Save the raw word itself when the original is correct. Skip unverifiable readings. The CLI rejects missing or already answered items. In Python, `project.confirm(item, actual, source="user")` returns the same ID on an identical retry. Retract before changing an answer. Retraction removes the label from learning and leaves the original observation in storage. SQLite stores local text and cues in plaintext. Without a database path, Python sessions are temporary.

## What changes

Ordinary project review uses cues and prior feedback. Only `project.review(text, active_transfer=True)` also previews uncued corrections. An exact verified error can recur if the candidate passes the dictionary and shape checks. English transfer to a different lowercase word needs a recurring edit from at least two distinct verified targets, a unique dictionary result and no conflicting vote. The extra transfer step skips recognized words, Python keywords and built-in names. Mark other identifiers and protected spans yourself. Han recurrence requires the same previously verified spelling, a known visual confusion and a common target. Review every change before using it.

## Screenshot evaluation

We captured real Chrome regions of [Python library documentation](https://docs.python.org/3.13/library/index.html), its [Chinese translation](https://docs.python.org/zh-cn/3.13/library/index.html) and the coverage report generated from this repository at 0.14.0. PP-OCRv5 mobile ran locally. We froze visible DOM text before OCR and checked training items against it. These were simulated confirmations, with no human time study or retraining of OCR weights. No project glossary was supplied. Each of three separate batches had eight training regions, at most five checks and eight fresh evaluation regions per scale. Both versions received the same checked answers. The new version also used the optional transfer preview.

| Fresh batch | Reference characters | PaddleOCR | 0.14.0 | 0.15.0 |
| --- | ---: | ---: | ---: | ---: |
| English at 50% | 2,135 | 109 | 106 | 106 |
| Mixed Chinese and English at 50% | 1,076 | 124 | 124 | 118 |
| Code at 50% | 3,681 | 1,165 | 1,163 | 1,161 |
| All at 50% | 6,892 | 1,398 | 1,393 | 1,385 |
| Same regions at 75% | 6,892 | 8 | 8 | 8 |

We summed per-image Levenshtein distances after NFKC normalization and case folding, retaining Han characters, ASCII letters and digits in reading order. This metric ignores code punctuation, indentation and case. A second check retaining case and punctuation but dropping whitespace gave 1,842 → 1,838 → 1,830 edits at 50%. Out-of-order lines still dominate some code samples. Use the underlying source wherever possible.

The 50% training queue exposed 13 errors in 15 checks. Random selection from those same candidate pools found 9.35 on average over 20 fixed seeds. With the new transfer logic, random checks left 1,389.3 edits on average on the fresh 50% set. Selecting the top five per batch left 1,385. With zero labels both versions had 1,393 edits. The 0.14.0 control used the new queue's answers through its existing learning API. The original 0.1.0 matcher required a closed catalog, so it has no comparable open-text result.

An earlier tuning pass changed a correct `dict` to `diet` on a different 75% sample. The transfer guard now protects Python names. The fresh evaluation used different files and pages after this fix. Small samples, repeated layouts and shared fonts limit generalization. These results do not establish long-term improvement.
