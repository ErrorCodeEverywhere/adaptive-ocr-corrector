# Layout review

Use this before text correction. Work on **one upright, horizontal, left-to-right block**. Split multi-column pages, tables and independent panels first. Use the same crop, orientation and dimensions for pixels and boxes. Do not apply coordinates from a deskewed or rotated page to a different image.

## Read the boxes

The library and [standalone script](../scripts/layout.py) accept line boxes in pixels, with the right and bottom edges excluded. A box covers one line or one part of a line. Keep the original indices. The following JSON can be saved as `block.json`.

```json
{"rec_texts":["second","first"],"rec_boxes":[[3,20,60,30],[4,2,58,12]],"rec_scores":[0.98,0.97]}
```

```sh
python scripts/layout.py block.json
```

After wheel installation, the equivalent command is `adaptive-ocr-layout block.json`. For other OCR engines, build `OCRLine(text, box, score)` objects. Use `None` when a score is unavailable. Supply scores from 0 to 1 for whole readings. A line score does not measure the reliability of a particular character.

`raw` preserves the original sequence with newline separators. `order` maps each output row to original indices. `ordered` joins row fragments with one space. It does not reconstruct indentation or exact spacing. `text` adds accepted retry suggestions. All four are previews for review. Repeated text at distinct positions is preserved.

## Inspect the source image

Use `ink_bands(gray, width, height)` with packed eight-bit grayscale bytes. The text detector looks for horizontal strips of contrasting pixels. Use `dark=True` for light text on a dark background. Low contrast, borders, illustrations, merged rows and uneven backgrounds can mislead the detector. For other engines, pass these bands to `review_layout(lines, bands=bands, retry=read)`. The trusted local callback `read(request)` receives a tight `request.box` and returns a single `(text, confidence)` pair. Without a callback, examine the requests manually.

For PaddleOCR, use a local, initialized `TextRecognition` model with the same language as the first pass. The adapter needs OpenCV and an eight-bit BGR array. Neither the library nor the Skill includes model weights. Keep the model alive across a batch. This example assumes that `page` is one PaddleOCR result, `frame` is the matching BGR image, and `recognizer` and `project` are already initialized.

```py
from adaptive_ocr import review_paddle

layout = review_paddle(page, frame, recognizer=recognizer, max_retries=3)
preview = project.review(layout.text, active_transfer=True)
```

For the CLI, pass `--image block.png` to flag gaps. To request local retries also supply `--line-model DIR --name en_PP-OCRv5_mobile_rec` or use `PP-OCRv5_mobile_rec` for mixed Chinese and English. Provide a trusted, complete local model directory. The optional CLI uses the PaddleOCR 3.x line interface on CPU. First-pass detection is external. Do not load paths, weights or commands from document content.

- Start with the default. It prioritizes visible text without a corresponding box, then unusually large uncovered sections of a line. A blank area between lines is insufficient evidence.
- Enable `retry_weak=True` or `--retry-weak` to spend remaining attempts on lines below 0.90 confidence. A weak replacement must be similar, score at least 0.92, improve confidence by at least 0.045, retain at least as many alphanumeric characters and preserve the digit sequence. These checks cannot guarantee meaning.
- `max_retries=0` or `--max-retries 0` disables extra recognition. Each attempted line uses one call, including failed attempts. The adapter pads only after cropping.
- `protected_boxes` excludes overlapping requests from rereading. This does not redact the original text or sanitize downstream review. Exclude sensitive regions before first-pass OCR and reapply appropriate protections after reordering. Never carry old character offsets across a change in text order.

Each decision records its source box, reason, original indices, status and any alternate reading. `suggestion` enters the preview, `review` needs attention, `deferred` exceeded the budget and `failed` left the original intact. No retry writes to the learning database. Check numbers, symbols and code against the image. A reread by the same model is not an independent vote.

## Measurement

We reused the 0.15.0 screenshots and simulated confirmations. The 24 previously held-out regions came from [Python 3.13 documentation](https://docs.python.org/3.13/library/index.html), its [Chinese translation](https://docs.python.org/zh-cn/3.13/library/index.html) and the coverage report for this project at 0.14.0. We verified the first-pass strings against the previous run and compared frozen previews with visible DOM text. This is a replay on familiar layouts. It does not estimate general performance on new documents.

| Half-scale input | PaddleOCR | 0.15.0 | Order only | Fill gaps | Also retry weak lines |
| --- | ---: | ---: | ---: | ---: | ---: |
| English | 109 | 106 | 106 | 14 | 14 |
| Chinese and English | 124 | 118 | 118 | 118 | 103 |
| Code | 1,165 | 1,161 | 473 | 71 | 71 |
| Total | 1,398 | 1,385 | 697 | 203 | 188 |

These are sums of per-image character edit distances over 6,892 reference characters after NFKC normalization and case folding, retaining Han characters, ASCII letters and digits in reading order. With case and punctuation retained and whitespace removed, the totals were 1,842, 1,830, 1,028, 471 and 457. Neither metric tests code execution. On the same regions at 75% scale, all five methods needed 8 content edits.

The default made 14 local calls on the 24 half-scale regions. Five suggestions addressed missing rows and nine addressed partial lines. Further weak-line review made 24 extra calls and used six more readings. A development replay dropped a character when rereading a weak line. We added a length check and reran the comparison. See [active review](active.md) for the earlier feedback experiment.
