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
