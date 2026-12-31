# Composite titles

Use title mode for short catalog labels such as a product line and an item type. It needs a trusted set of possible titles. If the list may be incomplete, treat every approximate result as tentative. For ordinary words use [context and feedback](context-learning.md). For serial numbers and repeated OCR readings use [field matching](field-matching.md).

## Input and scope

Run `python scripts/context.py input.json --project shop --auto` from the skill directory. This uses the same local storage preference and project history as word mode. Pass a nonempty `titles` list on each title request. The list is used for that request only. Keep distinct project keys for unrelated editions or languages.

```json
{
  "titles": ["Cedar Studio 丝巾", "Cedar Studio 帽子", "Alder Studio 丝巾", "Alder Studio 帽子"],
  "fields": [
    {"id": "shop-01", "raw": "Cedar Studio 丝中", "context": "服饰标签"}
  ]
}
```

The first observation is too weak to resolve a two-character suffix. If the user confirms the intended word, record feedback with the same ID and raw text. Supply the current catalog again when checking the next label.

```json
{
  "titles": ["Cedar Studio 丝巾", "Cedar Studio 帽子", "Alder Studio 丝巾", "Alder Studio 帽子"],
  "feedback": [
    {"id": "shop-01", "raw": "Cedar Studio 丝中", "actual": "Cedar Studio 丝巾", "source": "user", "cues": ["服饰标签"]}
  ],
  "fields": [
    {"id": "shop-03", "raw": "Alder Studio 丝中", "context": "服饰标签"}
  ]
}
```

The second reading can now suggest `Alder Studio 丝巾`. It reuses the confirmed suffix under another name. The entire new title must still exist in the supplied list. This does not authorize replacing every `中` with `巾`.

## How to check a decision

1. The helper ignores whitespace and case for lookup. Collisions stay unresolved. A protected field cannot produce a suggestion. A confirmed whole reading needs a matching local cue.
2. The most frequent interior word can serve as a separator if it occurs in a majority of titles and in at least two. A slightly damaged separator must have a unique best alignment. Without a common separator, the first word and remaining text form the two parts. For mixed lines with a missing separator the helper can try a Latin name paired with a Han suffix. It cannot reconstruct arbitrary reading order.
3. The helper compares each part in its own position. An existing part cannot be silently changed to fit a different combination. A confirmed misread of a whole part can transfer in the same position. An isolated character substitution needs evidence from two distinct target terms. Conflicting labels block the affected rule. Revising feedback rebuilds the patterns on the next request.
4. The candidate list contains up to five close matches. Lower edit costs indicate smaller changes. An ordinary edit costs 10, selected Latin lookalikes cost 3, and a learned substitution costs 1. The winner must fit both part limits and lead by at least 5. Weak boundaries require extra support. Costs are heuristic and do not represent probabilities.
5. Inspect `basis` and `title_patterns`. A `structure` suggestion used the catalog and part boundaries. A `learned-part` suggestion used a reduced edit cost, which may or may not have changed the winner. A `confirmed` suggestion reused a whole reading. Compare with a clean history to measure the effect of learning.

Keep the raw OCR unchanged. Never treat a suggestion as feedback or a guessed label as evidence. In a benchmark, freeze the input and candidate list, group related frames together, predict first, then supply the verified labels. For a stricter comparison, withhold every training round that contains the target family.
