# Read a table crop with a local engine

Use this opt-in mode for a small, tightly cropped table on a light background. It works best with visible rules separating rows and columns. Leave the first pass available for comparison. Redact private areas before sending pixels to a model. This mode rejects protected boxes.

Install the optional image dependencies and configure one [local engine](start.md). This example assumes a trusted local GLM-OCR server.

~~~python
import os
from adaptive_ocr import OCR

with OCR.vision("glm-ocr", port=8080, api_key=os.environ.get("ADAPTIVE_OCR_LOCAL_KEY")) as reader:
    result = reader.read_table("table.png", max_retries=16)
    print(result.raw)
    print(result.text)
    print(result.decision, result.retries, result.review_required)
    for cell in result.cells:
        print(cell.row, cell.column, cell.box, cell.text, cell.verified)
~~~

For the same server, use the installed CLI or the standalone Skill from its own folder.

~~~sh
adaptive-ocr-image table.png --engine glm-ocr --port 8080 --cells --max-retries 16
python scripts/image.py table.png --engine glm-ocr --port 8080 --cells --max-retries 16
~~~

Use the server's actual port. Keep the response as JSON. The automatic router and text-only output are unavailable for this mode. Existing calls to `read()` keep their previous behavior. `--kind table` is a layout hint and does not enable this feature.

## Selective retries

Pass `smart=True` to `reader.read_table("table.png", smart=True)` or add `--smart` alongside `--cells`. Plain `--cells` still uses the full 0.30 strategy. The retry budget remains an upper limit.

~~~sh
adaptive-ocr-image table.png --engine glm-ocr --port 8080 --cells --smart
~~~

The reader estimates how much visible ink the first reading accounts for. On some rows it checks short labels before deciding whether to reread a long final column. `coverage-skip` keeps the first reading without cell calls. `prefix-skip` returns just the cells checked so far. A skipped row can still be incomplete. To inspect all eligible cells, rerun without `--smart`. Do this for critical numbers, irregular layouts or suspected omissions. The reader may still skip unrecognized grids or simple rows in full mode.

## Read the result

* `raw` is the full region read at 2× with 32 pixels of white padding. `text` is a preview. Always verify a change against the image. Whitespace and quote styles can differ.
* `recovered` means the first reading matched a unique sequence of complete cells and the same engine read each omitted cell consistently on two crops. These reads can share the same error. A true `verified` flag records that agreement only. It does not indicate human verification.
* `row-order` means the first reading followed visual lines across cells. The preview groups lines by cell. `wrap-order` moves one existing word into its column when local evidence supports the move. An inferred borderless row cannot add missing text.
* Cell positions are zero-based. Boxes are half-open coordinates in the original crop. The cell list can be empty or partial if there was no grid, insufficient budget, or an engine failure. A preview is plain text. Do not treat it as an exported spreadsheet.
* `max_retries` limits additional calls per image, including verification. It defaults to 16 and accepts 0–64. Zero returns the enlarged first reading. At most 32 occupied cells are processed in one crop. Split larger tables into small sections.

Ordinary single-line rows with enough tokens can skip retries. Wide gaps, merged cells, skew, ambiguous repeated values and broken rules can prevent repair. Check numbers, formulas, missing rows and inferred columns by hand. A disagreement, truncated first reading or failed retry keeps the initial text.

## 中文说明

使用 `reader.read_table("table.png", smart=True)` 或 `--cells --smart` 开启按需重读。程序估计首轮文字是否覆盖可见内容，有时先核对左侧标签。`coverage-skip` 表示没有额外读格，`prefix-skip` 表示只检查了部分前置单元格。这两种情况都保留首轮文字，仍可能漏读。核对关键数值或需要单元格明细时，建议去掉 `--smart` 使用完整模式。

输入浅色背景的表格局部截图，尽量保留外框。先遮盖敏感区域，再选择一个本地引擎。使用 `--cells` 或 `read_table()` 才会开启局部重读。默认最多额外调用 16 次，设为 0 可单独查看放大加边的首轮结果。

`raw` 保留首次识别，`text` 是供复核的预览。缺格时，系统要求整图结果能与已读到的完整单元格唯一对应，再用同一引擎核对缺失内容。无边框时仅尝试调整已有词的位置。两次读数相同也可能同时读错，尤其要检查数字、单位和公式。复杂合并单元格、倾斜表格和整页文档建议先分区。
