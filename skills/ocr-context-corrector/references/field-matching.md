# Field matching

Use the catalog for the relevant date, language, region and field. Check whether it is complete. An absent entry may be new or outside its scope. If the catalog is unavailable, give the transcription and explain which lookup remains open.

## Keep records separate

1. Group readings by page and cell, or by frame and stable object position. Recheck alignment after scrolling. Never borrow a neighboring price, suffix or quantity. Keep earlier confirmed records when a later frame is unclear.
2. Match the full field exactly first. Check each part of a composite key, such as series plus serial number. A generic icon may identify a category. It cannot establish the series. A missing common label is tolerable for a lookup only if the remaining fields uniquely identify the entry.
3. If exact matching fails, compare small, visually plausible edits within the field. Filter by a known schema only if it actually applies. Avoid unconstrained nearest matches. When the source and a catalog disagree, preserve both and describe the discrepancy.
4. Compare all readings of the same field. If they support conflicting entries, keep them unresolved. A single candidate in an incomplete list remains tentative. Do not let duplicate readings outvote contradictory evidence.

## Optional local check

Use [match_fields.py](../scripts/match_fields.py) for short fields that share a catalog. It takes a UTF-8 JSON file and writes a JSON array to stdout. It uses the Python 3.9+ standard library. From the skill directory run `python scripts/match_fields.py input.json`. Without Python, apply the same checks manually.

```json
{
  "catalog": ["A10", "A1O", "系统"],
  "fields": [
    {"id": "row1", "raw": "Al0"},
    {"id": "row2", "raw": "A10", "reads": ["A1O"]},
    {"id": "row3", "raw": "系纟充"}
  ]
}
```

The first and third fields suggest `A10` and `系统`, respectively. The second has conflicting exact matches. With two edits allowed, the first would also match `A1O` and become ambiguous.

Use a unique string `id` per region and provide other readings of that same region in `reads`. Keep all values as strings, including numbers. Skip blank cells. Each string can have up to 256 Unicode code points. Use separate runs for different catalogs.

The default `max_edits` is 1. Set it to 0 to disable glyph edits. Increase it to 2 or 3 only when the field structure and image justify several distinct confusions. For example, a two-letter prefix followed by three digits can justify testing `ABIOO` against `AB100` with a budget of 3. Inspect every surviving candidate. The optional top level `pairs` replaces the built-in list. For example, `"pairs": [["未", "末"], ["rn", "m"]]` permits only those two bidirectional substitutions. The helper never chains substitutions on the same glyph.

By default, the helper preserves case, spacing and code points. For a field where OCR inserts spaces between Han characters, set `"join_han": true`. After checking the unmodified string for an exact hit, it removes ASCII spaces between adjacent unified Han ideographs in the lookup only. For example, `机 体 编 号 01` becomes `机体编号 01`. Even with zero glyph edits this is a suggestion. Keep this option off for intentional spacing and never use it to merge cells.

Each reading keeps only its exact hit if present. Otherwise it keeps every allowed candidate. The result includes the raw value, per-reading evidence and the intersection of candidate sets.

| Status | Meaning |
| --- | --- |
| `exact` | All readings are identical catalog entries. |
| `suggestion` | One candidate fits all reads within the chosen rules. Verify it before accepting. |
| `ambiguous` | Several candidates fit. |
| `conflict` | At least one reading matches, but none fits every reading. |
| `unmatched` | No reading matches. Recheck the image and catalog version. |

The helper does not inspect images, validate catalog completeness or score confidence. Its output can contain private data. Keep it with the source material.
