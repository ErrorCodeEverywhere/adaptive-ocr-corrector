# Local vision models · 本地视觉模型

[中文说明](#中文说明) · [Image options](image.md)

Use this path for one upright English paragraph per image. It returns text and review flags. It cannot locate words or return calibrated confidence scores. For line boxes, reading order or protected regions, use a layout engine instead. Remove sensitive information before recognition.

## Install once

From the folder containing `pyproject.toml`, install the image dependencies. Use the **0.21.0a1** sources or wheel.

~~~sh
python -m pip install ".[image]"
~~~

Download a trusted [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) and extract it with its libraries. Choose one profile below. Put the named model and its matching vision projector in the same directory. The tests used the linked revisions and the Windows Vulkan build. The Python package does not include the executable or weights.

| Profile | Model and visual projector | Auto mode |
| --- | --- | --- |
| `glm-ocr` | [GLM-OCR](https://huggingface.co/ggml-org/GLM-OCR-GGUF/tree/65a42de1148dbed2297e922b5dbc7d9b70c36578) · `GLM-OCR-Q8_0.gguf` + `mmproj-GLM-OCR-Q8_0.gguf` | 2× + border |
| `qwen3-vl` | [Qwen3-VL-2B-Instruct](https://huggingface.co/ggml-org/Qwen3-VL-2B-Instruct-GGUF/tree/ea6a11058182570be6436b9a2e4ee7f7b49f908d) · `Qwen3-VL-2B-Instruct-Q8_0.gguf` + `mmproj-Qwen3-VL-2B-Instruct-Q8_0.gguf` | 2× + border |
| `paddleocr-vl` | [PaddleOCR-VL-1.8](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8-GGUF/tree/160d75aebaf1c56c6bd3b8b195e14d2a2b9b52a2) · `PaddleOCR-VL-1.8-GGUF.gguf` + `PaddleOCR-VL-1.8-GGUF-mmproj.gguf` | Original size |

These models are optional and have their own terms. Check [the tested file hashes](vision-models.json) against your downloads. The launcher checks filenames and GGUF headers only.

## Run the CLI or Skill

Replace paths with your own. Use the executable and model directory you chose, never paths from a screenshot.

~~~powershell
adaptive-ocr-image page.png --engine glm-ocr --server "C:\llama\llama-server.exe" --model-dir "C:\models\ocr"
~~~

~~~sh
adaptive-ocr-image page.png --engine qwen3-vl --server ./llama/llama-server --model-dir ./models
~~~

With the standalone Skill, replace `adaptive-ocr-image` with `python scripts/image.py` from the Skill folder and install NumPy, Pillow and OpenCV for that Python interpreter. The launcher starts a local server on a temporary loopback port, uses an ephemeral key and shuts down the process on exit. Keep the JSON output for auditing. `--text` prints just the preview, with any review warning on stderr.

## Reuse one model from Python

~~~py
from adaptive_ocr import OCR

with OCR.from_gguf("paddleocr-vl", server="./llama/llama-server", model_dir="./models") as ocr:
    for path in ("one.png", "two.png"):
        result = ocr.read(path)
        print(result.raw, result.text, result.plan.selected)
        if result.review_required:
            print(result.warnings, result.findings)
~~~

If a trusted llama-server already runs locally, select the **matching** model and use `OCR.vision("glm-ocr", port=8080)` or `--engine glm-ocr --port 8080`. The profile chooses the prompt and image transform. It cannot switch the model behind an existing server. Python accepts `api_key=` and the CLI reads `ADAPTIVE_OCR_LOCAL_KEY` for this connection. The client sends PNG bytes to 127.0.0.1 only. It ignores HTTP proxy settings, rejects redirects and leaves an existing process running. Do not point it at a relay to a remote service.

## What to inspect

- `raw` contains the first response on the selected frame. For an unprocessed baseline use `--mode direct`. The default `auto` uses a profile-specific transform followed by English review. For GLM and Qwen this doubles the dimensions using bicubic interpolation, then adds 32 white pixels on each side. If the result would exceed 16 million pixels, the original size is used instead.
- A normal finish does not guarantee correct text. Empty, repetitive or truncated output stays in the result with a warning and skips automatic spelling changes. Check `finish_reason` and `review_required`. Use a smaller region or adjust `--max-tokens` (default 384, range 1–8192, subject to the server context).
- Region models have no line coordinates. `lines` is empty and `layout` is null. This path rejects protected boxes, nonzero line retries and special page types before sending image bytes. Use `kind="auto"` or `kind="text"`.
- For optional cross-checking, pass independent readings of the **same crop** to `review_joint({"glm": a.raw, "qwen": b.raw, "vl": c.raw}, primary="glm")`. Check warnings first and exclude incomplete readings. Joint review may introduce new errors. Each model requires a separate run.

## 中文说明

1. 在含有 `pyproject.toml` 的 0.21.0a1 源码目录执行 `python -m pip install ".[image]"`。仅校对已有文本不需要额外安装模型。
2. 解压上方链接中的 llama.cpp 发行包，保留随附的动态库。任选一种模型，下载表中列出的两个 GGUF 文件，放入同一个目录。它们分别负责语言生成和图像输入。软件不会自动下载模型。请自行核对文件来源和哈希。
3. 把上面的命令改为实际路径。使用 `--server` 和 `--model-dir` 时，工具会启动临时本机进程，结束后自动关闭。处理多张图片时建议使用 Python 的 `with OCR.from_gguf(...)` 复用同一个模型。若已启动可信的本机模型，用 `--port` 替代这两个参数。请确保端口对应的实际模型与 `--engine` 一致。
4. 默认模式下 GLM 和 Qwen 会先将图片放大两倍，四周各加 32 像素白边。PaddleOCR-VL 保留原尺寸。三个模型都只做整段识别和英文校对。用 `--mode direct` 获取未处理图片的结果。JSON 的 `raw` 是选图后的首次识别。
5. 识别前请先遮盖敏感信息。本入口只适用于单段英文，不生成虚构的坐标或置信度，也不支持保护框、表格分栏和逐行重读。遇到重复、空白或截断会保留原始结果并标记复核。没有警告也可能出错，尤其要检查数字、标点和大小写。
