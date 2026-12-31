# Reproducing the 0.39 comparison / 复算 0.39

> Historical protocol. Earlier source revisions are identified for provenance and are not bundled here.

For a quick check of the published counts, use `python benchmarks/render.py --check` at the repository root. The steps below cover the full experiment and require a separate working directory. The repository contains source links, code and hashes only. The input documents, model weights, OCR transcripts and generated images stay local.

The run used Windows, Python 3.12, pypdfium2 5.15.2, Pillow 13.0.0, NumPy 2.2.6, OpenCV 4.10.0, Node Playwright 1.62.1 and desktop Chrome 159.0.8154.58. Font files, display metrics and browser changes may affect the pixels. See [the frozen protocol](protocol.md), [source files](sources.json) and [expected hashes](expected.json).

1. Copy this directory to a clean folder outside the repository. Place the 22 documents listed in [sources.json](sources.json) in a subfolder named `source` using the indicated names. The physical constants file is plain text, stored under the original experiment's local name `constants.html`. Follow each publisher's terms. If an upstream file changes, matching its historical digest may require a preserved snapshot.
2. Obtain trusted local source trees at 0.37 (historical revision `111c64879f525219cdc3cfa5dc2f4d53f33205d5`) and 0.38 (historical revision `3e1dcbd94abd80c5a3913b4e6a984da291dad9be`). Pass their root folders to the first command. The preparation script checks source hashes and stages the reader files. The current working directory for every command below is your fresh copy of this folder.
3. Make Playwright available to Node and point the `CHROME` environment variable to a trusted Chrome executable. The browser reads offline local snapshots. Check your local GLM-OCR and Qwen3-VL-2B runtime using [the vision instructions](../../skills/ocr-context-corrector/references/vision.md). The supplied model directory must contain the listed files and `bin/llama-server.exe`.

~~~sh
python -I -B verify_sources.py PATH_TO_037 PATH_TO_038
python -I -B material.py
node capture.cjs
python -I -B freeze39.py
python -I -B run39.py PATH_TO_LOCAL_MODEL_DIRECTORY
python -I -B verify39.py
python -I -B score39.py
python -I -B diagnose39.py
~~~

Check the frozen hashes before starting OCR. A mismatch indicates a different run. The recognizers receive pixel arrays, with input paths keyed by image digest. The scoring process reads the references separately. Run without Python optimization flags. If inference stops, repeat it in the same folder to resume from saved per-image predictions. Never mix outputs from different readers or image snapshots.

The deterministic selection and reference pipeline is tied to the original local snapshots. The same pixels may still produce different predictions on other hardware. A matching reference hash cannot guarantee a matching speed. The comparison uses one warmed pass per timed image and configuration. It excludes model startup, image decoding and file writes. The 3,000 bootstrap draws sample original regions within each of the five groups. Related paragraphs, domain overlap and shared templates limit the scope of inference.

## 中文说明

在仓库根目录运行 `python benchmarks/render.py --check` 即可核对汇总表和图表。完整实验请把本目录复制到仓库外的空目录。按来源清单准备 22 份文件和指定的两个历史版本，再运行上方命令。字体、浏览器或上游文件变化都可能造成哈希不一致。遇到不一致时，请把新结果视作另一次实验。

先固定输入和参考文本，识别阶段只传像素，评分时再加载参考答案。每个尺寸都包含同样的 500 个区域。计时样本的五种配置独立运行，其余图片仅在同图内按引擎、模式、像素和尺寸复用读数。诊断脚本额外统计 HTML 表格中的文字和数字，保留主评分。请勿将生成的素材和模型提交到公开仓库。
