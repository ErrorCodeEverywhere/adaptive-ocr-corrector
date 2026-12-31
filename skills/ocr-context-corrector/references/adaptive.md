# Choose an OCR engine for one crop

With a single PP-OCRv5 reader, b19 can restore subpixel strokes in small labelled screenshots and re-read individual rows. It needs the included panel filter and access to the existing reader's recognition model. No second OCR model or runtime training is required. A change of unit prefix can change the scale of a result. Check IDs and units against the image, even when two crops agree. For some ambiguous rows, the reader compares the complete line with a separate crop of the ID or signed measurement. For small colour screenshots, the bundled panel_profiles.npz compares the ink distribution of similar characters. It can miss letters on unfamiliar fonts or mistake a zero for O. Validate the preview against the original. The optional font_checks.npz table estimates a common rendering style from several words. It helps check short IDs, decimal points, signs and units. When it cannot find a reliable match, the earlier preview remains available. Always check values against the original before use. On eligible short records, b19 also checks disputed values against unfiltered row views and keeps the original ID when enlargement alone is insufficient. The desktop priority filter leaves all review flags intact.

b19 可对带有彩色子像素边缘的短记录做笔画恢复，再用同一个 PP-OCRv5 复读可疑行。它不训练用户数据，也不另装 OCR。两种裁切来自同一张图片，可能同时判断错误。部分读数会单独裁出编号或带符号数值，与整行复读结果核对。部分小字截图还会用随包提供的 panel_profiles.npz 比较相似字符的笔画分布。陌生字体下可能无法区分 0 与 O。b18 也会根据几个单词的间距与笔画分布，从 font_checks.npz 选取合适的参照来核对短字段。缺少可靠证据时保留原有预览。b19 还会在短记录上检查初读与放大图的编号冲突。保留的字段不代表整条记录都正确。桌面端优先筛选保留所有复核标记。请核对编号、单位前缀与小数点。

With a single PaddleOCR reader in adaptive mode, short labelled records can reuse that reader's line recognizer. Weak IDs can also trigger two local stroke filters. Keep the raw text and inspect the preview before exporting. A tilde in front of a number can mean an approximation rather than a minus sign. Always check this distinction in the original. Direct mode bypasses retries.

仅固定使用一种 PaddleOCR 时，短记录可按需复读可疑行。遇到读数冲突，请保留原文，检查编号、正负号和单位。波浪号可能表示近似值，不能只看预览就当作负数。直接模式不复读。

Use `adaptive` for a cropped English passage, table, short label or numeric field. For a mixed document, see [page segmentation](mixed-page.md). The router only considers the readers you supply. It loads local factories on demand and reuses them while the context stays open. It does not download models or inspect available GPU memory.

## Quick start

Install the [image extras and local models](vision.md). The example uses existing GLM-OCR and Qwen3-VL-2B files. Adjust both paths. A second model can increase memory usage and first-use latency.

~~~python
from adaptive_ocr import OCRRouter

with OCRRouter.from_local(
    server="bin/llama-server.exe",
    model_dir="models",
    profiles=["glm-ocr", "qwen3-vl"],
    strategy="adaptive",
) as router:
    result = router.read("crop.png")
    print(result.primary, result.reason, result.text)
    if result.review_required:
        print(result.warnings, result.readings[result.primary])
~~~

~~~sh
adaptive-ocr-image crop.png --engine auto --strategy adaptive --server bin/llama-server.exe --model-dir models --profiles glm-ocr qwen3-vl
~~~

From the Skill directory, replace `adaptive-ocr-image` with `python scripts/image.py`. Use multiple PNG paths before the options to reuse the loaded readers. The default JSON output preserves readings and warnings. Do not rely on a text-only preview for important measurements.

For a CPU-only setup with local PaddleOCR installed, specify just the detector and recognizer. This uses one engine for all crop types.

~~~sh
adaptive-ocr-image crop.png --engine auto --strategy adaptive --detector models/PP-OCRv5_mobile_det --reader models/en_PP-OCRv5_mobile_rec
~~~

## Windows desktop text

For small, light-background crops the Windows reader can select a desktop filter before its usual subpixel checks. `windows-desktop` enlarges both axes 4×. `windows-monochrome` widens grayscale text 5× and enlarges it vertically 4×. Use `plan.source_box()` to map working boxes back to the original. The filter can mistake symbols for letters. Keep the original image and review warnings, especially for code and numerical data.

## Selection and fallback

| Input | First choice if available | How it is handled |
|---|---|---|
| Prose | GLM-OCR | One padded reading, usually at 2×. Windows OCR can use 3× for very small text. |
| Recognizable table structure | GLM-OCR | Smart cell checks with up to 16 additional calls |
| Compact line | Qwen3-VL-2B | Check the first reading. A leading quantity triggers two additional views. A short label keeps the first reading. |
| Explicit code or columns | A layout reader | Existing layout handling |

Windows OCR checks tiny text for consistent colour shifts along letter edges. For light crops up to 65,536 pixels with a median ink height of at most eight pixels, `windows-restored` uses a fixed filter to recover strokes and reads at 4×. The padded image must fit within 4,096 pixels per side. A large uncovered line prefix can trigger one 3× retry. A matching suffix and compatible boxes are required for a `windows-prefix-preview`. Check the original line and coordinates in `raw` and `lines`.

Other eligible subpixel crops use `windows-subpixel` at 3×. Above eight pixels, at least two lines are required and the maximum median height is nine pixels. Without colour shifts, `windows-small-text` applies below eight pixels or at eight pixels if ink covers at least one eighth of the crop. The padded 3× image must fit within 4,096 pixels per side and 16 million pixels in total. Check the source whenever `check-small-text` appears. Thin strokes can still be distorted.

When a reader fails or returns an unusable first pass, the router tries another configured reader. It preserves failure details. A lone reader can still try cell recovery on an empty table. Very large crops can fall back to a direct reading and a warning.

Use `kind="text"`, `kind="table"` or `kind="value"` to override the crop type. CLI equivalents are `--kind text`, `--kind table` and `--kind value`. Keep `--cells`, `--value`, column constraints and cross-check mode for an explicit single-engine workflow. Redact sensitive content before routing.

* `primary` names the selected engine. `calls` lists engine attempts, excluding internal cell or field retries. `reason` describes the route.
* `raw` belongs to the first reader that returned a result. A fallback can make that different from the final reader. Inspect `readings[primary]` for the selected ImageResult, TableResult or ValueCheck.
* `table:weak-columns` indicates uncertain gaps. A `table-no-grid` warning means no reliable cell repair was possible. Borderless rows can still look like prose. Check reading order by hand.
* A leading number is a clue, not proof. A version label can resemble a measurement. Missing signs, repeated wrong readings and ambiguous decimals still require source verification.

The original balanced strategy remains the default. This option selects an engine for one region. It does not segment a full page or run all installed models.

## 中文说明

Windows OCR 会先检查浅底小字的笔画特征。`windows-desktop` 将宽高各放大四倍，`windows-monochrome` 将灰度文字横向放大五倍、纵向放大四倍。请用 `plan.source_box()` 将坐标映射回原图。滤镜可能混淆符号和字母，代码和数值尤其需要核对。

Windows OCR 在自适应正文模式下会检查字形边缘的颜色变化。浅底图像存在规律性的通道偏移、可见行高中位数不超过 8 像素且区域不超过 65,536 像素时，`windows-restored` 使用固定滤镜恢复笔画，再放大到四倍识别。加边后每边最多 4,096 像素。行首有大片笔画未覆盖时可额外重读一次。看到 `windows-prefix-preview` 请核对原图，`raw` 和 `lines` 保留首次读数和坐标。

其余符合条件的子像素图像沿用三倍放大的 `windows-subpixel`。行高中位数超过 8 像素时须至少有两行且中位数不超过 9 像素。缺少子像素信号时，行高中位数低于 8 像素的正文沿用 `windows-small-text`。恰好 8 像素时还要求笔画至少覆盖区域的八分之一。看到 `check-small-text` 时请核对原图，细笔画仍可能失真。

裁好一个区域后，使用 `--engine auto --strategy adaptive`。程序优先让 GLM-OCR 读正文和表格，紧凑的单行先交给 Qwen。如果读数像数值，才额外复核两次。没有配置某个引擎时，会从可用引擎中选择。资源有限时可以只指定 PP-OCRv5 的本地模型目录。

返回结果中的 `primary` 表示选用的引擎，`reason` 表示路径。遇到弱列间距提示或数字字段，请对照原图。明确知道类型时，可用 `--kind` 指定。混合页面可使用[分区识别](mixed-page.md)。默认流程保持不变。
