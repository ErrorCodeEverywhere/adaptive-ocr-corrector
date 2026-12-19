# Local vision models · 本地视觉模型

[中文说明](#中文说明) · [Image options](image.md)

The default path reads one upright English paragraph per image. For page order, use --page --smart. Its local layout checks provide region boxes. Model responses do not provide word locations or calibrated confidence. Remove sensitive information before recognition.

## Install once

From the folder containing `pyproject.toml`, install the image dependencies. Use the **1.1.0a10** sources or wheel.

~~~sh
python -m pip install ".[image]"
~~~

Use the [official signed Windows app](#windows-runtime) or a trusted llama-server distribution with its matching libraries. Choose one profile below. Put the named model and its matching vision projector in the same directory. The tests used the linked revisions and the Windows Vulkan build. The Python package does not include the executable or weights.

| Profile | Model and visual projector | Auto mode |
| --- | --- | --- |
| `glm-ocr` | [GLM-OCR](https://huggingface.co/ggml-org/GLM-OCR-GGUF/tree/65a42de1148dbed2297e922b5dbc7d9b70c36578) · `GLM-OCR-Q8_0.gguf` + `mmproj-GLM-OCR-Q8_0.gguf` | 2× + border |
| `qwen3-vl` | [Qwen3-VL-2B-Instruct](https://huggingface.co/ggml-org/Qwen3-VL-2B-Instruct-GGUF/tree/ea6a11058182570be6436b9a2e4ee7f7b49f908d) · `Qwen3-VL-2B-Instruct-Q8_0.gguf` + `mmproj-Qwen3-VL-2B-Instruct-Q8_0.gguf` | 2× + border |
| `paddleocr-vl` | [PaddleOCR-VL-1.8](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8-GGUF/tree/160d75aebaf1c56c6bd3b8b195e14d2a2b9b52a2) · `PaddleOCR-VL-1.8-GGUF.gguf` + `PaddleOCR-VL-1.8-GGUF-mmproj.gguf` | Original size |

These models are optional and have their own terms. Check [the tested file hashes](vision-models.json) against your downloads. The launcher checks filenames and GGUF headers only.

## Windows runtime

On Windows, the library recognizes both the traditional `llama-server.exe` and the official [ggml-org single-file app](https://github.com/ggml-org/llama-install.sh). The latter starts as `llama.exe serve`. The matched test used Windows x64 Vulkan build b13219, with a valid Authenticode signature from Hugging Face at test time. Different builds and CPU targets can have different hashes.

Verify the publisher and signature of the executable you obtained from the official distribution before using it. Keep Windows protection enabled. The library accepts an explicit path, checks the file name and GGUF headers, then starts the server offline on loopback with a temporary key. The library does not certify a binary's publisher. A successful `--doctor` reports file availability only.

~~~powershell
$server = 'C:\tools\llama\llama.exe'
$models = 'C:\models\ocr'
Get-AuthenticodeSignature -LiteralPath $server | Select-Object Status, SignerCertificate
adaptive-ocr-image --doctor --server $server --model-dir $models
adaptive-ocr-image page.png --engine glm-ocr --server $server --model-dir $models --page --smart
~~~

Replace the paths with local ones. For a standalone Skill, replace `adaptive-ocr-image` with `python scripts/image.py` from the Skill directory. You can choose `qwen3-vl` or `paddleocr-vl` with the corresponding weights. The `--local-dir` layout uses `bin/llama.exe` and `models/` on Windows. If both executables exist, the traditional one keeps precedence. Use `--server` and `--model-dir` to choose the single-file app explicitly.

Windows 支持两种入口。旧版程序使用 `llama-server.exe`。官方签名单文件版使用 `llama.exe`，库会自动添加 `serve` 子命令。请从官方渠道取得适合电脑的程序，先核对签名和发布者，保留 Windows 安全保护。测试所用 b13219 的签名发布者为 Hugging Face。软件自检只检查文件和模型头，不能替代签名核验或实际读图。

若两个程序都在同一目录，建议显式指定 `--server` 和 `--model-dir`。旧的 `llama-server.exe` 仍优先用于自动目录发现。单文件版无需替换旧 DLL。选用单个引擎时也能使用 `--page --smart`。直接比较原图请用 `--mode direct` 并移除分区参数。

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

1. 在含有 `pyproject.toml` 的 1.1.0a10 源码目录执行 `python -m pip install ".[image]"`。仅校对已有文本不需要额外安装模型。
2. Windows 可选用上面的签名单文件版本。若使用传统 llama-server，请保留配套动态库。任选一种模型，下载表中列出的两个 GGUF 文件，放入同一个目录。它们分别负责语言生成和图像输入。软件不会自动下载模型。请自行核对文件来源和哈希。
3. 把上面的命令改为实际路径。使用 `--server` 和 `--model-dir` 时，工具会启动临时本机进程，结束后自动关闭。处理多张图片时建议使用 Python 的 `with OCR.from_gguf(...)` 复用同一个模型。若已启动可信的本机模型，用 `--port` 替代这两个参数。请确保端口对应的实际模型与 `--engine` 一致。
4. 默认模式下 GLM 和 Qwen 会先将图片放大两倍，四周各加 32 像素白边。PaddleOCR-VL 保留原尺寸。三个模型都只做整段识别和英文校对。用 `--mode direct` 获取未处理图片的结果。JSON 的 `raw` 是选图后的首次识别。
5. 识别前请先遮盖敏感信息。默认单段模式不生成词级坐标或置信度。分区请使用 --page --smart，返回的区域框来自本地版面分析。遇到重复、空白或截断会保留原始结果并标记复核。没有警告也可能出错，尤其要检查数字、标点和大小写。
