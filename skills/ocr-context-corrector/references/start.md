# Install and check locally · 安装与自检

[中文说明](#中文说明) · [Model files](vision.md) · [Routing](routing.md)

[Candidate self-test and feedback recovery / 候选版自检与恢复](release.md)

Windows x64 users with the Full Package can extract the ZIP and double-click **Install.cmd**. This includes Python and a bilingual setup wizard. Other packages use the steps below.

Windows x64 完整版自带独立 Python。解压后双击 **Install.cmd** 打开向导。源码或 Python 专用包可按下方步骤安装。

## Install once

Use a fresh source directory with Python 3.9 or later. Run one of the following commands from the folder containing pyproject.toml.

~~~sh
python install_local.py --image
~~~

For text-only review omit `--image`. Installation uses pip and may require internet access. The installer creates a local `.venv`, installs there and runs a short example. It leaves an existing environment untouched. Model weights, PaddleOCR and llama.cpp are separate. Use the commands in `.venv/Scripts` on Windows or `.venv/bin` on Linux and macOS. Activation is optional.

For a local text-only install with the matching wheel, copy the wheel next to the script and use:

~~~sh
python install_local.py --offline --wheel adaptive_ocr_corrector-1.1.0a10-py3-none-any.whl
~~~

Adding `--image` offline requires compatible dependency wheels in the same folder.

## Check, then read

Use only trusted files. The optional shortcut accepts `bin/llama-server.exe` or a trusted signed `bin/llama.exe` on Windows or `bin/llama-server` on other platforms, plus the [GGUF files](vision.md) in `models/` under a common folder. Run the checks without an image. They inspect packages, file names and headers. They do not start a model, download files or verify model quality. A requested profile must have both files. Without a profile, one complete pair is enough. Use --profiles to restrict the check. Existing explicit --server and --model-dir paths are still supported.

~~~powershell
.\.venv\Scripts\adaptive-ocr-image.exe --doctor --local-dir C:\OCR
.\.venv\Scripts\adaptive-ocr-image.exe first.png second.png --local-dir C:\OCR --strategy balanced
~~~

~~~sh
.venv/bin/adaptive-ocr-image --doctor --local-dir ./ocr
.venv/bin/adaptive-ocr-image first.png second.png --local-dir ./ocr --strategy balanced
~~~

Use `python scripts/image.py` in the Skill directory with the same arguments after installing the image dependencies. A single image retains its JSON schema with a new advisories list for routed results. Multiple PNGs use one model context and produce one JSON line per image in input order. A record has a zero-based index and a result. A decoding failure ends the run. Already written records remain available. The text-only output flag accepts one image at a time.

## Review levels

An advisory preserves the reader output and evidence. It never changes a word. A differing peer spelling can become an advisory only if another reader confirms the primary, including case, punctuation and word boundaries after whitespace normalization. The outlier must look like a corrupted lowercase nonword. A narrow rule also handles quotes around underscored labels. Numeric and protected-token conflicts still require manual review. A shared OCR error can escape detection. Use `--strict-review` to restore manual review for advisories. This restores the older alert threshold, not a guarantee that every character is correct.

Accurate mode can overlap the already loaded GLM and PP-OCRv5 readers when using `OCRRouter.from_local`. Activation, fallback handling and later readers stay on demand. To limit concurrent work use `--serial` or `overlap=False`. Reader objects provided directly by the caller stay serial.

## 中文说明

1. 在新的源码目录运行 `python install_local.py --image`。脚本创建独立的 .venv，安装后自动运行示例，不覆盖已有环境。常规安装可能联网下载依赖。只校对已有文字时可去掉 --image。模型、权重及 llama.cpp 需要另行准备。
2. 把可信的签名版 llama.exe 或传统 llama-server 程序及配套动态库放在同一根目录下的 bin 中，模型文件放在 models 中。使用上述命令中的 --doctor 检查依赖与文件头，不会启动模型或下载权重。指定 --local-dir 后，未选引擎时自动启用路由。四引擎复核还需要按[路由说明](routing.md)配置 PP-OCRv5。
3. 多张 PNG 可以一次传入，放在选项之前。程序按输入顺序逐行输出 JSON，index 从 0 开始，result 保留识别内容和审计信息。中途出现解码错误时会停止，之前的输出仍有效。单张图片用法不变。
4. 普通提示保存在 advisories，仍可查看各引擎读数。若连标点或大小写也需要人工核对，请添加 --strict-review。涉及金额、编号等重要信息仍请核对原图。
5. 准确模式会在本地 GLM 与 PP-OCRv5 均已载入时并行执行这两项检查。电脑负载高时可加 --serial。首次载入和用户自行传入的读数引擎仍按顺序运行。
