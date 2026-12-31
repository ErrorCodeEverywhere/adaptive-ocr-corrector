# Read a mixed English page

Use this optional mode for a screenshot with separate paragraphs, columns, a table or a standalone measurement. Redact sensitive material first. Use ordinary single-crop [adaptive routing](adaptive.md) when the screenshot is already one region.

~~~python
from adaptive_ocr import OCRRouter

with OCRRouter.from_local(
    server="bin/llama-server.exe", model_dir="models",
    profiles=["glm-ocr", "qwen3-vl"]
) as router:
    page = router.read_page("page.png", max_regions=16)
    print(page.text, page.warnings)
    for region in page.regions:
        if region.error:
            print(region.box, region.error)
            continue
        reading = region.result
        print(region.box, reading.primary, reading.reason, reading.text)
~~~

Use trusted local paths for [model setup](vision.md). The installed CLI and standalone Skill support the same option.

~~~sh
adaptive-ocr-image page.png --engine auto --page --server bin/llama-server.exe --model-dir models --profiles glm-ocr qwen3-vl
python scripts/image.py page.png --engine auto --page --server bin/llama-server.exe --model-dir models --profiles glm-ocr qwen3-vl
~~~

## Prioritize a batch for review / 批量复核顺序

~~~sh
adaptive-ocr-image a.png b.png c.png --engine windows --page --smart --review-queue
~~~

This optional mode prints one JSON array after reading the batch. Each entry has a zero-based input `index`, `points`, `reasons`, `review_required` and the original page `warnings`. OCR text and file paths are omitted. Higher scores come first, with ties in input order. Missing readings, conflicts, suspicious symbols and unfamiliar spellings raise priority. Names and technical terms can also raise it. Points are for sorting only. A low score cannot certify a reading.

If you already have page results in Python, reuse them without running OCR again.

~~~python
from adaptive_ocr import rank_pages

for item in rank_pages(pages):
    print(item.index, item.reasons, pages[item.index].text)
~~~

给 `--page` 加上 `--review-queue` 后，程序会先处理整批图片，再按复核优先级输出一个 JSON 数组。每张图保留原有的复核标记和警告。输入编号从 0 开始，同分时按原顺序排列。队列不含原文或路径。专有名词也可能提高分数，低分仍须按需核图。已有识别结果时可直接调用 `rank_pages(pages)`，无需重读图片。

Run the second command from the Skill directory. Both commands return JSON. You can supply several PNGs before the flags. Page mode selects the adaptive strategy for each region. It does not download missing readers or modify the default routing strategy.

## Reading the output

- `regions` lists boxes in estimated reading order. Coordinates are zero-based, half-open bounds in the source image. Cell coordinates inside a region are relative to that crop. Add its left and top offsets to locate a cell on the original page.
- The page's `raw` and `text` join the region readings with separators. They strip surrounding whitespace from each block. Inspect `region.result` for the original strings and warnings. Neither combined string is a separate whole-page reading.
- `region-budget` means the page was read as one image instead of discarding excess regions. The default cap is 16. Choose 1–64 with `--max-regions`. The cap limits regions, not individual engine requests. Each can trigger retries.
- `inferred-cell-order` asks you to verify an apparent wrapped label. `single-region` means no confident cut was made. A failed region retains its box and error type. The merged preview omits it. Check `review_required` before using the text. If all regions fail, the call raises an error.

This heuristic uses whitespace and ink. It cannot reconstruct every reading order or export a faithful spreadsheet. Complex borderless tables, dense pages, decorative backgrounds and skew may mislead it. Use a separate [value check](values.md) for critical measurements.

## 中文使用提示

多段正文、双栏、表格和独立数值混排时，可使用 `router.read_page()` 或 `--engine auto --page`。默认上限 16 个区域，超过上限会回到整图读取，避免只保留前几块。区域数量和模型调用次数不同，表格重读和数值复核会额外调用引擎。

按 `regions` 核对坐标、引擎、原文与警告。部分区域失败时，合并预览会缺少相应内容。请先查看错误信息。边框不明显、间距不规则或需要精确抄录符号时，应对照原图。

## Selective page splitting

For mixed batches, try `router.read_page("page.png", smart=True)`. This is a separate page policy. `read_page()` still applies the full 0.36 segmentation logic, and `read()` still processes one crop. The CLI requires `--page --smart`. Use a trusted local model setup as shown above.

~~~sh
adaptive-ocr-image page.png --engine auto --page --smart --server bin/llama-server.exe --model-dir models --profiles glm-ocr qwen3-vl
~~~

The program first estimates ink height and checks for two broad areas with a continuous gutter and overlapping vertical spans. A heading can sit above them. Without strong column evidence it prefers one whole reading. On an incomplete first reading it can retry by region. Repeated text alone is not proof of a failed table read.

| Decision | What happened |
|---|---|
| `whole` | The first whole-page reading was retained. |
| `split-columns` | Parallel columns triggered region OCR. |
| `split-narrow` | Two tall blocks with a narrow but persistent gap triggered region OCR. For tiny nested columns in Windows-only smart mode, both sides must contain ink on at least three shared lines. |
| `split-large` | The whole 2× padded frame would exceed the image pixel limit. |
| `split-fallback` | A failed, empty or truncated whole reading led to region retries. |
| `failed-regions` | Every retry failed. Inspect the incomplete whole reading and the errors. |
| `empty`, `single`, `region-budget` | The page was blank, indivisible or over the region limit. |
| `regions` | Ordinary full segmentation ran. |

Check `decision`, `warnings` and each region. A prior incomplete reading is available in `first_pass` when one exists. The selector cannot prove that a complete-looking reading has the correct order. Narrow gutters, lists that look like two columns and unusual tables can lead to a poor choice. A single whole-page result has no per-cell detail unless the crop itself triggers a table check. For critical values, verify the image directly.

## 按需分区

使用 `--engine auto --page --smart` 或 `router.read_page("page.png", smart=True)`。左右两栏之间有足够空白、且纵向重叠时，直接分区。普通上下排列先整图读取。整图结果为空、截断或读取失败时，可以回退到分区。原来的 `--page` 仍会按完整流程分区。

查看 `decision` 可以了解最终策略。若发生回退，`first_pass` 会保留已有的首轮结果。窄栏和密集表格仍可能误判。需要区域明细时，请沿用完整分区。

### Spanning headings and symbol previews in 0.38

Use the same `--engine auto --page --smart` or `router.read_page(path, smart=True)` entry point. A single title may cross a persistent gutter below it. When both text blocks start together and have enough lines, the reader finishes the left block before starting the right one. A short sidebar, several heading lines or a spanning footer can still confuse this test. Inspect `regions` in order.

The smart page preview may turn a Markdown table into tab-separated cells when borders in the image support the row and column counts. It may also render a small set of complete math expressions in ruled tables. Two separate rows must provide evidence. Readers can still mistake literal source for generated markup. No formula is executed.

| Page warning | How to review it |
|---|---|
| `table-format-preview` | Compare the plain cells with the raw delimiters. |
| `math-cell-preview` | Check the relationship signs, units and powers in the image. |
| `check-table-markup`, `check-math-markup` | Layout evidence was insufficient. Inspect the retained syntax. |
| `check-numeric-dash` | A number begins with a dash. Check its intended meaning and glyph. |

`page.raw` retains the joined original readings. Inspect `region.result.raw` and `region.result.text` for individual regions before page formatting. A tab in the preview carries no guarantee of cell alignment. The default `read_page()` path does not apply these formatting rules.

### 0.38 的跨栏顺序和符号预览

仍使用 `--page --smart`。检测到单行标题下方存在连续栏间空白、两侧文字起点接近且有足够行数时，先读完整个左栏。多行标题、跨栏页脚和短侧栏仍可能干扰判断。

表格线与行列数相符时，程序可以把 Markdown 表格转成制表符分隔的预览。至少两行有明确的公式写法时，才尝试还原少数单位、指数和关系符。出现 `table-format-preview` 或 `math-cell-preview` 时，请把 `page.text` 与 `page.raw` 和原图核对。遇到疑似负号会标记 `check-numeric-dash`，保留原字符。默认的 `read_page()` 不启用这些规则。

## Table text and review

Use `--engine auto --page --smart` for a page preview. For a complete, isolated HTML table with visible horizontal rules, the preview uses tabs between cells and newlines between rows. The original reading remains in `page.raw` and the region evidence. The reader does not execute markup. Unknown tags or attributes, conflicting spans, incomplete rows and missing visual evidence leave the reading unchanged with `check-table-markup`. A successful conversion adds `html-table-preview` and still requests review.

Spanned cells have a value at the top left and blanks in the covered slots. Leading and trailing tabs can represent empty cells. The display cannot recover a missing value or distinguish a covered slot from an empty cell. Use the raw reading for literal code and check signs, units and columns against the image.

~~~python
page = router.read_page("page.png", smart=True, strict_review=True)
print(page.decision, page.review_required, page.warnings)
print(page.text)
print(page.raw)
~~~

In smart mode, a single region can be informational. An ordinary text block with at least four words and no detected risk signals keeps `decision="single"` without automatically requiring review. A model warning, an incomplete read, numeric content, selected symbols or unbalanced brackets can keep the flag. This filter cannot detect every wrong letter. Add `--strict-review` or `strict_review=True` to restore the single-region notice and surface reader advisories. It changes flags only. It does not require manual approval on every multi-region page. Plain `--page` still uses the full segmentation path.

## 表格文字与复核

使用 `--engine auto --page --smart`。若读数为完整的独立 HTML 表格，且图片横线与行数相符，`page.text` 按行展示，以制表符分隔单元格。跨行或跨列的内容只在左上角保留一次，其余位置留空。开头和结尾的制表符也可能代表空单元格。原始读数保留在 `page.raw` 和各区域中。

`html-table-preview` 表示生成了需核对的预览。标签不全、结构冲突或缺少图像依据时，保留原文并提示 `check-table-markup`。转录代码请查看原文。重要数值、符号、单位和单元格位置仍需对照原图。

普通单段正文不再仅因无法继续分区就触发复核。数字、特定符号、括号不配对、模型告警或不完整读数等仍可能触发提示。逐字校对可使用 `--page --smart --strict-review` 或 `router.read_page(path, smart=True, strict_review=True)` 恢复单区域提醒。它不改变读数，也不保证能找出所有错字。

## Small text and quotes

The 0.41 changes apply to `router.read_page(path, smart=True)` and `--page --smart`. No new engine is required. A single ordinary text region that would otherwise skip review keeps a warning if the median visible line height is below nine pixels or unavailable. This estimate measures ink in the input, not a typographic font size or a model confidence score.

| Warning | What to check |
|---|---|
| `check-small-text` | Verify a small or unmeasurable text block against the source. |
| `windows-label-preview` | Check an alphabetic label recovered from an empty compact region in a column. The original region and `page.raw` keep the first result. |
| `check-underscore` | Compare identifiers with the image. A space may stand for an underscore, or a double underscore may have become a single one. |
| `check-quote-pair` | Check quotation marks, including a missing closing single quote or a pair read as letters. |
| `check-lookalike` | Check the case of letters next to a slash. A lowercase `l` may represent an uppercase `I`. |
| `check-line-fragment` | Check for a stray letter at a line break that repeats the start of the next word. |
| `check-word-coverage` | Compare each line with the image. One line appears to contain an extra group of letters. |
| `quote-preview` | Compare the suggested curly double quotes in `page.text` with `page.raw` and the region result. |

Smart mode checks for missing underscores in single text blocks that would otherwise pass without review. It compares short strokes below the letters with the number of underscores and pairs in the reading. It leaves the text unchanged and makes no extra OCR call. The check skips images over one million pixels or blocks with more than 256 candidate strokes. Faint or joined strokes can escape detection.

The word count check needs 3 to 64 lines. The image and the reading must agree on the line count and on the number of words in every line except one. Unclear spacing can hide an omission. These warnings apply to the block as a whole. They leave the reading unchanged.

For English multi-column text, the preview can change the first matched pair at the start of a region if the first glyph shows curvature at two contrast thresholds. It does not insert missing quotes. Very small text, ambiguous strokes and likely source code can suppress the preview. A font with slanted straight quotes may still fool it. Keep the original for exact transcription and inspect the image.

## 小字复核与引号预览

Windows 单引擎智能分栏中，短标题空读时可以按正文补读。只有纯英文字母和空格组成的候选才进入预览。看到 `windows-label-preview` 时，请核对原图和空读区域，原始结果仍保存在 `page.raw` 中。

使用 `--page --smart` 或 `router.read_page(path, smart=True)`。本来可以免复核的单段正文，如果可见文字行高的中位数低于 9 像素，或无法估计，就保留 `check-small-text` 提示。这里测量输入图中文字实际占用的像素，不能直接换算为字号或置信度。

看到 `check-underscore` 时，请对照原图检查标识符，例如 `load_data` 是否被读成了 `load data`，或 `__name__` 是否少了下划线。智能模式只在原本可免复核的单段正文中检查字母下方的短横线，保留原读数，不额外调用 OCR。图片超过 100 万像素或候选笔画超过 256 条时会跳过检查。笔画过淡或粘连时仍可能漏报。

看到 `check-quote-pair` 时，检查单引号是否缺失或被读成字母。`check-lookalike` 提醒你核对斜线旁的小写 `l` 和大写 `I`。`check-line-fragment` 提醒你检查行尾是否多出了下一行的首字母。

`check-word-coverage` 表示某一行可能漏词。它只检查 3 至 64 行的单段正文，要求图文行数一致，且只有一行的图像比读数多出一组疑似单词的笔画。间距不清时仍会漏报。这些提示针对整段，保留原读数。

双栏正文仅在首个引号的像素笔画和上下文都支持时，才会尝试把开头第一对双引号改成弯引号。不会补写缺失引号。看到 `quote-preview` 或 `check-quote-pair` 时，请对照原图与 `page.raw`。斜体、特殊字体和低清图片容易混淆。需要逐字转录时保留原始读数。

### Using one installed reader / 使用单个本机引擎

You can run the page workflow from the Skill folder with either installed reader below. Replace the example paths with local files. The Windows command needs the English OCR language pack. The Tesseract.js command needs the installed module and English language data. Use `--engine auto` with configured local models for automatic model selection. The single-reader path uses only the named reader, with the same region and review rules.

~~~sh
python scripts/image.py page.png --engine windows --page --smart
python scripts/image.py page.png --engine tesseract-js --module-dir PATH_TO_TESSERACT_JS --language-file PATH_TO_ENG_TRAINEDDATA_GZ --page --smart
~~~

在 Skill 目录中运行上面的命令。Windows OCR 需要已安装的英语识别语言包。Tesseract.js 需要填写本地模块目录和英语语言文件路径。两种单引擎模式都可追加 `--strict-review`，无需启动额外模型。
