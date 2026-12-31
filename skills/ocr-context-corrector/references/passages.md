# Passage review

Use the [context helper](../scripts/context.py) to check a block of prose. Feed separate table cells or columns as separate requests. The helper requires OCR text. It does not read pixels.

## Input

```json
{
  "text": "A survey ofbirds. Cli-\nmate change. Compare cen size.",
  "terms": {
    "climate": {"cues": ["change"]},
    "cell": {"cues": ["size"], "variants": ["cen"]}
  },
  "phrases": ["of birds"],
  "protected_spans": [[0, 1]],
  "min_confidence": "medium"
}
```

The proposed text is “A survey of birds. Climate change. Compare cell size.” The full input remains in `passage.raw`. Each entry in `passage.edits` gives the original `start` and exclusive `end`, the original and proposed strings, the rule, supporting evidence, confidence tier and whether the proposal was applied. Offsets count Unicode code points in the original string. The Python class returns a `TextResult` with the same fields.

A passage request reads existing history and any supplied temporary vocabulary. It does not save the passage or create feedback. Omit `--save`. Automatic writes are disabled for these requests. Do not combine `text` with fields, titles, feedback or retractions. To learn a verified observation, record only the eligible word and short cues separately.

## Which changes appear in the proposed text?

| Tier | Typical evidence |
| --- | --- |
| `high` | A matching confirmed label or several direct cues for an eligible spelling rule. |
| `medium` | A supported spelling pattern, an explicit phrase split, or a joined word with a matching cue. Stronger project patterns can also qualify. |
| `low` | Indirect links, aliases, gap reconstruction, a weak project pattern or an unconfirmed line wrap without a cue. |

The default `medium` applies high and medium proposals. `high` applies only the high tier. `low` includes all suggestions. Lower tiers remain visible with `applied=false` when held back. Confidence describes evidence strength, not a calibrated probability. An ambiguous or unknown token may stay unchanged with no edit. Use individual fields if you need a decision for each token.

## Boundaries and meaning

* Supply two-word phrases such as `of birds` to restore an omitted space. The split must be unique. A known intact spelling, a conflicting split or direct feedback can prevent it. A unique phrase can take priority over a weak rule that would drop letters.
* A single space inside a known term can be removed when nearby words justify the join. The helper can rejoin hyphenated line wraps, preserving known hyphenated forms. It avoids joining across tabs, blank lines and wide gaps. Use explicit protected spans for literal quotations, proper names or sensitive regions. Adjacent words may also be guarded when the span covers a separator.
* Define cue aliases with `aliases` on a word entry. For example, if `forest` has the alias `woodland`, a nearby “woodland” can support a term whose cue is “forest”. Aliases are single-hop, skipped when ambiguous, and cannot by themselves turn an arbitrary word into a candidate.
* A weak `shared-cues` proposal needs an observed error or a unique learned shape, plus at least two shared vocabulary cues. `damaged-span` requires matching letters on each side of a short visible artifact and a matching cue. Neither is a general language model.
* The helper uses up to two original whitespace-delimited tokens per side. It makes no iterative substitutions. For unsegmented Chinese prose or complex layouts, provide individual fields with explicit context. Suggestions still need source verification.
