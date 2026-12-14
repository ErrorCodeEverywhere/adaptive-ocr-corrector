# Page review

Use one upright region with a consistent layout. The default reading direction is left to right. Separate spanning headings, sidebars, merged cells, rotated pages and mixed panels before review. Keep each original OCR result and its image in the same coordinate frame.

## Start with geometry

The standard library path accepts `OCRLine` objects and needs no model. Call `review_page(lines)` or use the [standalone helper](../scripts/layout.py) with the same input fields as [single-block layout](layout.md). The wheel command is `adaptive-ocr-layout`. From the source root, try the following.

```sh
adaptive-ocr-layout examples/page.json --kind auto
adaptive-ocr-layout examples/page.json --kind table --divider 70 --divider 140
```

Omit `--kind` to keep the original single-block command. Set `--kind` explicitly when the automatic result is wrong.

| Kind | Output and limits |
| --- | --- |
| `columns` | Reads down each column. A persistent gutter helps separate columns. Supply increasing pixel positions with `dividers=[x1, x2]` if necessary. Inspect `crossing-box` and `unresolved-divider`. |
| `table` | Returns `cells` and tab-separated `text`. Repeated left edges or visible grid lines guide placement. Empty positions remain empty. Headers spanning columns and multiline cells need manual review. |
| `code` | Estimates indentation relative to the leftmost line in four-space levels. Override pitch in pixels with `character_width`. Review symbol changes, especially assignments, and check original punctuation. The output may not parse. |
| `text` | Reorders a single block, checks for gaps and optionally rereads local rows. |
| `auto` | Chooses a layout from box alignment, line lengths and Python-like cues. The image adapter also checks gutters and rulings. |

`order` maps output groups to original indices. `raw` retains the initial reading. `ordered` is the geometric preview. `text` adds formatting and accepted suggestions. `flags` records unresolved geometry, operator and indentation warnings, or partial Han edits. An empty flags list does not guarantee correctness.

## Local retries

Use a trusted local PaddleOCR line recognizer and a matching uint8 BGR image as described in [layout review](layout.md). No weights are bundled. For another engine supply `bands` and a local `retry` callback to `review_page`. Protected boxes block overlapping crop requests. Redact private pixels before first-pass OCR.

```py
from adaptive_ocr import review_paddle_page

result = review_paddle_page(page, frame, recognizer=recognizer, mode="auto")
```

- `off` performs no extra OCR. `gaps` limits retries to missing or incomplete rows.
- `auto` prioritizes gaps. If none consume the budget, it considers up to two low-confidence, small Han rows and ranks them by uncertainty and length. It adds padding around Han crops. A stronger reading can supply a visually similar character in a common word without overwriting unrelated text. In this case `partial-han` indicates that only part of the candidate was used.
- `full` also checks other weak rows within the budget. A stronger score can still produce a worse reading.
- `recover` is opt-in for severe omissions in Han prose. It can accept a longer reading even if very little of the first reading survives. Review every `verify-fragment` flag against the image. For a badly damaged block try `--kind text --mode recover --max-retries 6` with a local image and model. This increases exposure to spurious readings.

The initial limit is three calls. In automatic mode with the English pass enabled, the page reviewer can extend an unspecified limit to six for additional visible gaps after two strong English rereads. Pass `max_retries=3` or `--max-retries 3` to keep a hard limit. See [English review](english.md) for the post-pass and opt-out. Table and column modes suppress whole-row retries across separators. Crop individual cells or columns for a second pass. A decision marked `suggestion` is provisional. No mode stores feedback automatically.

## Evaluation

These measurements describe the 0.17.0a1 preview.

A first batch of 25 regions exposed cell alignment issues. After adjusting for small box overhangs, we evaluated 24 **different** regions at two resolutions. Six came from double-column ACL papers and 18 from Python documentation. Examples include [an ACL paper](https://aclanthology.org/2024.acl-long.609/), [function tables](https://docs.python.org/3.13/library/math.html) and [Chinese documentation](https://docs.python.org/zh-cn/3.13/library/queue.html). We used the PDF text layer, checked each line with a second extractor, and saved visible web text before recognition. The predictor received only OCR boxes, scores and pixels. All runs used empty feedback history and the same PP-OCRv5 mobile results.

| Lower-resolution regions | PaddleOCR | 0.16.0a1 | 0.17.0a1 auto |
| --- | ---: | ---: | ---: |
| Two-column paper strips | 2,903 | 2,903 | 2 |
| Table text | 7 | 7 | 7 |
| Code text | 249 | 21 | 21 |
| Chinese and mixed text | 717 | 550 | 507 |
| Total | 3,876 | 3,481 | 537 |

The measure sums per-image edit distances after NFKC normalization and case folding, retaining Han characters, ASCII letters and digits in reading order. The denominator is 7,428 characters. The higher-resolution versions of the same regions required 2,910, 2,910 and 8 edits respectively. Most of this improvement reflects reading order. The first catalog-only version has no comparable open-page result.

For 63 nonempty table cells, 42 matched in the correct position, up from 34 when we treated each previous row fragment as a cell. The old version had no table API. We compared exact cell text ignoring whitespace. Of 40 nonblank code lines, matching indentation rose from 13 to 32. Punctuation edits remained at 51 with automatic review and fell to 43 with full review. One code sample was classified as prose at both sizes. These tests do not establish that the output runs.

On a warm CPU, rotating the order of the two pipelines across 24 lower-resolution inputs gave 1,132 ms per region for the previous version and 1,058 ms for auto. The first OCR stage of the previous pipeline averaged 923 ms. On tables the new method avoided unnecessary retries. Chinese processing took longer. Hardware and image size affect these numbers.

After inspecting failures we added the optional recovery mode. On ten additional lower-resolution Chinese pages, raw OCR, the previous version, auto and recovery needed 496, 354, 337 and 298 edits. One image accounted for 36 of the 39 edits saved over auto. The higher-resolution versions all needed four edits in total. This is limited evidence for an optional fallback.
