# Local OCR routing · 本地 OCR 自动选择

[中文说明](#中文说明) · [Vision model setup](vision.md) · [Image options](image.md)

Routing is opt-in. The image CLI still defaults to PP-OCRv5. Choose a single engine in direct mode to transcribe an image without review. Redact sensitive information before recognition. Routing does not accept protected boxes. Model files, executables and OCR dependencies are separate.

For automatic selection across prose, tables and short fields, see [adaptive routing](adaptive.md). 默认模式不变，自动识别正文、表格和短字段可选用 [adaptive](adaptive.md)。

## Local setup

Install the image extras in the source folder with `python -m pip install ".[image]"`. For the three optional GGUF model pairs and the llama-server executable, see [the model list](vision.md). Pass a trusted directory containing only models you intend to use. By default the router discovers complete pairs in this directory. Use `--profiles` to restrict the selection.

~~~sh
adaptive-ocr-image page.png --engine auto --strategy balanced --server ./llama/llama-server --model-dir ./models --profiles glm-ocr paddleocr-vl
~~~

To enable the full comparison use the three pairs in the model directory plus PP-OCRv5 (requires local PaddleOCR and PaddlePaddle). On Windows, for example:

~~~powershell
adaptive-ocr-image page.png --engine auto --strategy accurate --server C:\llama\llama-server.exe --model-dir C:\models\vision --detector C:\models\PP-OCRv5_mobile_det --reader C:\models\en_PP-OCRv5_mobile_rec
~~~

For the standalone Skill run `python scripts/image.py` from the Skill folder with the same arguments. For batches use a context manager to reuse models. Run one image at a time per router. It opens configured readers on demand and retains them until the context exits. Several models may occupy memory at once. The router never downloads models or chooses a cloud service.

~~~py
from adaptive_ocr import OCRRouter

with OCRRouter.from_local(server="./llama/llama-server", model_dir="./models",
                          strategy="balanced") as router:
    for path in ("one.png", "two.png"):
        result = router.read(path)
        print(result.primary, result.calls, result.text)
        if result.review_required:
            print(result.warnings, result.edits, result.failures)
~~~

To use already loaded engines, supply a dictionary such as `OCRRouter({"glm-ocr": glm, "paddle": pp})`. Readers must have a compatible `read(frame, kind=...)` method. They stay caller-owned. Supported names are `paddle`, `windows`, `tesseract-js`, `glm-ocr`, `qwen3-vl` and `paddleocr-vl`. Register each independent reader only once. Existing servers can be supplied via `OCR.vision`. Use the actual profile for each server.

## Policies and limits

- **fast** uses one complete reader where possible. It prefers GLM if configured, then PP-OCRv5. The name describes its call budget. Which model is fastest depends on hardware and startup time.
- **balanced** prefers GLM for prose. Without GLM, it prefers PaddleOCR-VL on tiny text (ink height up to 9 px) and PP-OCRv5 on regular text. It asks for verification on small text, protected tokens, reader warnings or a reported line score below 0.90. Missing confidence is never converted to a numeric score.
- **accurate** requests a second reading even on ordinary prose, stopping early on agreement. It may use up to four readers. Disagreements can still leave the primary text unchanged. More checks can increase manual review.
- Explicit `--kind code`, `table` or `columns` requests require a layout reader. Auto does not detect every non-prose region. Empty, truncated or repetitive readings can trigger fallback. If every engine fails, the call raises an error. If all returned text is incomplete, inspect warnings before using it.
- A one-letter spelling proposal requires two matching peer readings, including a layout engine. A title-case candidate also needs three witnesses. Digits, paths, identifiers, real-word conflicts and ambiguous changes are guarded. Automatic review can still miss a mistake shared by the readers. Always compare critical values against the image.
- `raw` is the first returned reading, which can be incomplete. `primary_text` is the selected engine's text before cross-checking. `edits` refers to that text. `readings` retains each response and may contain private data. `--text` only prints the final preview. Use JSON for audits.

### PaddleOCR-VL formatting

In review mode a narrow pattern recognizes a complete LaTeX underline enclosing a short plain-text label in English prose. The preview retains the label, restores escaped underscores and records offsets in `format_edits`. A changed reading always requires review. Partial commands, math expressions, numbers and likely source examples are preserved. Use `--mode direct` for literal TeX. This is a heuristic, not a TeX parser.

## 中文说明

1. 路由需要明确指定 `--engine auto`，不开启时沿用原来的单引擎流程。先按[视觉模型说明](vision.md#中文说明)准备可信的本地程序和权重。只放入想用的模型，或用 `--profiles` 限定候选引擎。每个模型第一次用到时才载入，批处理期间会占用内存。图片识别前请先脱敏。
2. 选 `fast` 优先用一个可用引擎。有 GLM 时优先 GLM。选 `balanced` 会在小字、数字或标识符、已有警告或行置信度低于 0.90 时请求复核。没有行置信度时不编造分数。选 `accurate` 主动交叉检查，最多使用四个引擎。
3. 没有 GLM 时，均衡和准确模式会根据字高和已配置引擎选择首读。代码、表格或分栏正文请显式指定 `--kind` 并提供版面引擎。仅配置视觉模型时可以提示分歧，但不会据此自动替换拼写。复现四引擎评测还需安装 PaddleOCR 和 PaddlePaddle，指定检测及行模型目录。
4. 拼写建议要求两个辅助引擎的整段字母数字读数一致，且至少一个提供版面信息。首字母大写的候选要求三个辅助引擎支持。数字、路径、标识符和有歧义的真实词保留主读数。多引擎也可能一起读错。金额和编号请核对原图。
5. JSON 中的 `raw` 是第一个返回的读数。主引擎回退后，`primary_text` 可能与之不同。修改坐标以 `primary_text` 为准。`readings` 含各引擎原文，不要公开包含私人内容的记录。
6. 单独使用 PaddleOCR-VL 的复核模式也能清理一类完整的下划线文字包装。只生成可追踪的预览，保留原文和偏移量。数学公式与真实 LaTeX 源码应使用单引擎 `--mode direct`。
