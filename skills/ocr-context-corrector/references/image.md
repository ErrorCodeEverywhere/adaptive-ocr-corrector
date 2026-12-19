# English image input · 英文图片入口

This preview reads one upright PNG region or one uint8 BGR array. It does not open URLs, process an entire PDF, install models or execute recognized text. The text-only library still uses the standard library.

[Optional local vision models · 本地视觉模型](vision.md)

## Keep an existing reader / 沿用已有引擎

[RapidOCR, EasyOCR, Umi-OCR and Python environments / 复用已有环境](existing.md)

Pass an initialized predictor to `OCR(existing_predictor)` when its `predict(input=...)` returns one Paddle-compatible result with `rec_boxes`, `rec_texts` and `rec_scores`. A custom adapter can instead implement `read_lines(bgr_frame)` and return `OCRLine` objects in working-image coordinates. No engine discovery or installation is needed in either case.

~~~python
from adaptive_ocr import OCR

with OCR.tesseract(r"C:\Program Files\Tesseract-OCR\tesseract.exe") as reader:
    result = reader.read("page.png")
    print(result.raw, result.text)
~~~

The native Tesseract adapter passes a PNG on stdin and reads TSV on stdout. An optional `language="eng+deu"` selects existing language data. See the [Tesseract CLI](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html). No language files are fetched.

若已有配置好的 Python 实例，可用 `OCR(existing_predictor)` 复用符合上述输出格式的预测器，或提供返回 `OCRLine` 的 `read_lines` 适配器。原生 Tesseract 通过标准输入输出传递 PNG 和 TSV；传入 `language` 时只使用已安装的语言包。只有文字结果时可直接使用 `review_english(text)` 或项目词库的 `correct_text(text)`。

## Windows OCR and Tesseract.js · 两种单引擎用法

Install the Python image extras from the project folder. Choose one local engine. Windows needs Windows PowerShell 5.1 and the en-US OCR language pack. Tesseract.js needs Node.js, the installed npm package and local English data. Only load trusted packages. Installation can require a network connection. Recognition uses local files.

在项目根目录安装图片依赖。Windows 用户需要系统自带的 Windows PowerShell 5.1 和英语（美国）OCR 语言包。Tesseract.js 需要 Node.js、可信的本地模块和英文语言文件。安装时可能需要联网，识别使用本地文件。

~~~sh
python -m pip install ".[image]"
adaptive-ocr-image page.png --engine windows
~~~

~~~sh
npm install tesseract.js@6.0.1 @tesseract.js-data/eng
adaptive-ocr-image page.png --engine tesseract-js --module-dir node_modules/tesseract.js --language-file node_modules/@tesseract.js-data/eng/4.0.0/eng.traineddata.gz
~~~

Use the same options with `python scripts/image.py` from the Skill folder if the package is not installed. The image dependencies are still required. For batches, reuse a worker and close it with a context manager.

~~~py
from adaptive_ocr import OCR

with OCR.windows() as ocr:
    result = ocr.read("page.png")
    print(result.plan.selected, result.raw, result.text)

with OCR.tesseract_js("node_modules/tesseract.js",
                      "node_modules/@tesseract.js-data/eng/4.0.0/eng.traineddata.gz") as ocr:
    print(ocr.read("page.png").text)
~~~

Both adapters run without Paddle by default. To enable local line retries, supply a compatible initialized Paddle line reader as `recognizer=` in Python or a trusted local English PP-OCRv5 mobile recognition folder via `--reader`. Windows omits confidence scores. Tesseract.js assumes a single English text block. Each worker request has a 120-second limit. Images are passed as PNGs through a local pipe. Protected rectangles constrain review, not first-pass recognition. Redact sensitive areas before calling any engine.

In auto mode Tesseract.js skips padding alone. Windows keeps tiny text at native scale when a line reader and a nonzero retry budget are available. For a direct comparison use `--mode direct`. The `raw` field is the first reading of the **selected** image, which may already be enlarged. A custom local adapter may implement `read_lines(frame)` and return an iterable of `OCRLine` objects with pixel coordinates in the prepared BGR image. Scores may be absent.

两个入口默认都不调用 Paddle。需要局部重读时，可用 `--reader` 指定可信的本地英文行模型目录。自动模式下 Tesseract.js 跳过单独加边。Windows 在允许重读且已配行模型时，对小字保留原尺寸。用 `--mode direct` 获取未处理图片的识别结果。`raw` 指选图后的首次识别。保护框仅限制后续复核，敏感内容应在首次识别前遮挡。批量使用时请用 `with` 关闭本地进程。

## Quick start

Install the image dependencies in a fresh environment with `python -m pip install ".[image]"`. The Paddle backend additionally needs a compatible CPU build of PaddlePaddle and PaddleOCR 3.x. Use locally installed, trusted model directories. This preview was tested on Windows with PaddlePaddle 3.2.2 and the mobile PP-OCRv5 detector and English recognizer. Model weights are separate. Ensure that the installed OpenCV packages do not conflict.

```py
from adaptive_ocr import OCR

ocr = OCR.from_local("models/PP-OCRv5_mobile_det", "models/en_PP-OCRv5_mobile_rec")
result = ocr.read("page.png")
print(result.plan.selected, result.plan.ink_height)
print(result.raw)
print(result.text)
```

Reuse the object across images. If you already have a compatible initialized detector and line recognizer, pass `OCR(engine, recognizer=reader)`. The first pass must return a single Paddle-style result with `rec_texts`, `rec_boxes` and `rec_scores`. Without a line recognizer the program can flag possible gaps but cannot reread them.

```sh
adaptive-ocr-image page.png --detector models/PP-OCRv5_mobile_det --reader models/en_PP-OCRv5_mobile_rec --mode auto
```

The standalone Skill uses `python scripts/image.py` with the same arguments. Add `--text` for preview text only. Default output is UTF-8 JSON. Use `--max-retries 0` to disable extra line reads. `--kind` accepts the region types in [page review](page.md).

| Mode | First pass | Review |
| --- | --- | --- |
| `direct` | Original | None |
| `pad` | Original size, 32 px white border | None |
| `pad_review` | Original size, 32 px white border | Layout and local retries |
| `enlarge` | 2× bicubic, 32 px white border | None |
| `review` | Original | Layout and local retries |
| `enlarge_review` | 2× bicubic, 32 px white border | Layout and local retries |
| `auto` | Choose once using ink height, margin and gutter | Layout and local retries |

Automatic mode measures the visible height of horizontal ink bands that are at least twice as wide as they are tall. At least two such lines are required to change the frame.

- At a median height of 9 pixels or less, enlarge 2× unless a wide, continuous central gap indicates columns. The detector checks for a gap at least 0.8 times the ink height, across five or more wide lines covering at least 70% of the measured rows.
- For likely columns with small text, or other text up to 16 pixels high, try white padding alone if the first or last substantial ink band is within 2 pixels of the edge and the image is at least eight ink heights wide. Otherwise keep the original size. The gap is a heuristic, not a proof of reading order.
- The pixel limit is 16 million. If doubling would exceed it, a tightly cropped image can still use padding if that fits. Explicit requests that exceed the limit fail. One call uses one full detector pass.

Use light backgrounds and upright horizontal crops. Dark backgrounds, rules and illustrations can confuse the selector. A token such as `1o0` raises `check-numeric-lookalike` for human review. The reader does not substitute a zero. This check is suppressed on protected pages.

## Audit and limits

`raw` refers to the first reading of the selected frame. `text` is its preview. `review_required` signals changes and detected uncertainty. A false value does not certify correctness. `lines` and `layout.decisions` use the working frame. Convert a retry box with `result.plan.source_box(decision.request.box)`. A crop entirely in padding can yield an empty source rectangle. `protected_boxes` uses original pixels and blocks overlapping local retries. It does not redact the first pass. Remove sensitive content before recognition.

## Margin and gutter evaluation

On the previous 100 regions, 0.19.1a1 required 55 content edits versus 65 for 0.19.0a1 and 185 for original-size review. Twelve regions improved and four regressed versus 0.19.0a1. Three of the nine original losses were recovered, all in two-column crops. The other six are still unresolved.

In a separate 72-region comparison, the initial candidate needed 49 edits versus 60 previously. Two correct full-size technical passages regressed. After the first safeguard, a further 24 technical passages showed another regression (4 edits became 6). The final selector restricts padding to a two-pixel vertical margin. It scored 47 and 4 on the respective replays. These are post-tuning figures. The final policy still needs independent evaluation.

The matched engine chart uses fixed first-pass images. It verifies unchanged review behavior and does not measure this input selector. Raw counts, not rounded accuracy, determine all reported differences.

## Earlier pilot on 100 regions (0.19.0a1)

We used 40 Python documentation passages, 43 excerpts from four Project Gutenberg books and 17 two-column strips from ACL papers. These are 100 distinct regions from 30 sources, not 100 independent publications. Each appears at one size. Web crops use 50%, 75% or 100% rendering. PDF strips use 60, 84 or 120 DPI. The visible DOM and the PDF text layer supplied the reference. A second PDF extractor checked the selected lines. Examples of source collections include [Python](https://docs.python.org/3.13/library/base64.html), [Project Gutenberg](https://www.gutenberg.org/ebooks/11) and [ACL Anthology](https://aclanthology.org/2024.acl-long.640/).

| Workflow | Character edits | Zero content edits | Zero edits retaining case and punctuation |
| --- | ---: | ---: | ---: |
| Original first pass | 14,186 | 28 | 10 |
| Enlarged first pass | 8,019 | 53 | 18 |
| Original + previous review | 185 | 58 | 26 |
| Enlarged + review | 55 | 65 | 25 |
| Automatic scale + review | 65 | 61 | 27 |

We summed per-image edit distances on 37,959 ASCII letters and digits after NFKC and case folding. The strict comparison removes only whitespace. Misordered columns inflate raw distances. Automatic selection enlarged 35 regions. Against the previous workflow, 17 improved, 74 tied and 9 worsened. Always enlarging before review did better on total content edits. This pilot is not a release gate and its sources must not reappear in the independent evaluation.

## 中文摘要

`pad` 在原图四周加 32 像素白边，不改变文字大小。`pad_review` 在此基础上加校对。`auto` 至少检测到两条有效文字带才调整画面。中位高度不超过 9 像素时通常放大两倍。若检测到连续的中央栏间距，则优先保留字形尺寸。文字高度不超过 16 像素、画幅足够宽且上下任一侧有效笔画距边界不超过 2 像素时，未走放大流程的输入可以只加白边。超过像素上限时按可行路径回退。每张只调用一次整图检测。

实际输出可查看 `plan.edge_space`、`plan.center_gutter` 和 `warnings`。数字中间出现易混淆字母会提示核对，保留原文。保护框不能替代脱敏，原图仍会进入首次识别。

旧 100 个区域的内容编辑数从 65 降到 55，之前 9 个退化区域恢复 3 个。首轮 72 个新区域从 60 降至 49，但有两个原尺寸样本退化。保护调整后又在 24 个新段落上发现一例退化。最终复查分别为 47、4。这两组参与过调整，不能当作最终策略的全新盲测。
