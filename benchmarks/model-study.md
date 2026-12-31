# English OCR on tightly cropped screenshots · 英文截图对照

[English README](../README.md) · [中文主页](../README.zh-CN.md) · [Aggregate counts / 汇总计数](model-study.json) · [Release tests / 公开版测试](README.md)

**2026-12-14 · Experimental evaluation using the 0.20.0a1 preview.** The published package has its own [500-passage comparison](../HISTORY.md#ocr-comparison). This pilot predates the [0.21 local profiles](vision.md). Gemini was tested separately in the web app.

**2026-12-14 · 本次实验使用 0.20.0a1 预览版。** 公开版的[对比测试](../HISTORY.zh-CN.md#ocr-效果对比)使用包含这 50 段在内的 500 段英文。这组试验早于 [0.21 本地模型入口](vision.md)。Gemini 仅用网页版单独测试。

![Pilot · 50 passages](models-en.svg)

## Inputs and scoring · 输入与计分

We took 25 paragraphs from 25 [Python 3.13 documentation](https://docs.python.org/3.13/library/) pages and 25 from 25 [Project Gutenberg](https://www.gutenberg.org/) books. We rendered each paragraph at three browser device scales with the same crop bounds. Visible ink height is approximate. The 150 images contain **50 distinct passages** from an existing regression set. Tight margins can cause missed lines. Performance on full pages, other languages and new sources remains untested here.

每档包含 25 段 Python 技术文档和 25 段英文书籍，参考答案取自网页原文。固定裁切位置后，按 100%、75%、50% 三档渲染。150 张图只有 **50 段不同的正文**。图中字高按可见笔画估算。紧贴段落裁切会增加漏行风险。这批数据用于回归测试，不能代表整页、其他语言或全新来源。

We sum per-image Levenshtein distances and divide by the number of reference characters. The chart shows one minus this error rate, floored at zero. The main score keeps ASCII letters and digits after NFKC and case folding. The strict score removes whitespace only. Each local scale has 14,027 alphanumeric or 14,783 non-whitespace characters.

逐图计算编辑距离，合计后除以参考字符总数得到错误率。图中正确率为 1 减去错误率，最低显示为 0%。主指标先做 NFKC 归一化与大小写折叠，只保留 ASCII 字母和数字。严格指标只去掉空白。每档两种口径分别有 14,027 和 14,783 个参考字符。

## Reading the columns · 三列分别测了什么

| Column / 列 | English | 中文 |
| --- | --- | --- |
| Raw / 原生 | One pass on the original crop at that scale | 直接识别该档截图一次 |
| Fixed 2× / 固定 2× | Double both dimensions with bicubic interpolation and add a 32 px white border on each side. One pass per image. | 双三次插值放大两倍，每边加 32 像素白边，识别一次 |
| Auto / 自动复核 | The preview selects the input size and margins. The first three engines can retry individual lines with Paddle. The other three use English text review only after recognition. | 由预览版选择尺寸和边距。前三行允许用 Paddle 局部重读，后三行在识别后仅进行英文文字复核。 |

The Windows and Tesseract.js auto results therefore include a second engine. We reused their stored readings and the PP-OCRv5 readings from the identical crops. The fixed 2× trial was added after observing sensitivity to image size. We reused results for identical prepared inputs. No human feedback, agent edits or model selection based on the answer key entered the scores.

Windows 和 Tesseract.js 的自动复核列允许调用第二个引擎。前三种引擎的原生及自动复核列沿用相同图片的存档结果。发现尺寸敏感性后，另加固定放大对照。相同的处理后图片复用同一模型的识别结果。未使用人工反馈或智能体改写，也未根据参考答案逐图选取最优输出。

### Local configurations · 本地配置

- PP-OCRv5 mobile detector and English mobile recognizer, Windows Media OCR en-US and Tesseract.js 6.0.1 with English LSTM, single block, 150 DPI.
- [PaddleOCR-VL-1.8 GGUF](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8-GGUF), [GLM-OCR Q8_0](https://huggingface.co/ggml-org/GLM-OCR-GGUF) and [Qwen3-VL-2B-Instruct Q8_0](https://huggingface.co/ggml-org/Qwen3-VL-2B-Instruct-GGUF) ran on [llama.cpp b13171](https://github.com/ggml-org/llama.cpp/releases/tag/b13171), Vulkan, temperature 0, seed 42, up to 384 generated tokens per image. These are region-level tests. The results do not reproduce full-document leaderboards.
- On raw 50% crops, GLM-OCR hit the generation limit on 14 images and Qwen on 15. Repeated text increased their edit counts to 15,072 and 17,040, both exceeding 14,027 reference characters. The two zeroes reflect that scoring floor.
- 低清原图中，GLM-OCR 有 14 张、Qwen 有 15 张达到输出长度上限。重复输出使编辑数分别达到 15,072 和 17,040，超过参考字符总数，因此两格显示为零。测试只识别段落，不能直接与整页文档榜单对比。

## Same four passages · Gemini 同图小样本

Gemini ran in the web app's Neon mode. Each scale used a separate temporary chat with the same four passages, two from each source category. Each chat received only the four images and a transcription instruction. We requested an immediate answer for the original-size batch and restarted the 50% batch after the first response stalled. No backend model ID was verified. Familiar public text may be easier to reconstruct from context.

Gemini 网页版显示为 Neon 模式。每档在独立临时聊天中上传四张图，文档和书籍各两段，只要求转录。原尺寸组使用了立即回答选项，低清组第一次输出停滞后整组重试。未核实后端模型编号。公开文章可能被上下文补全，四段不足以判断总体排名。

Each cell gives **alphanumeric edits / strict edits** on the same four images. Lower is better. Each scale has 1,173 alphanumeric and 1,237 non-whitespace characters. All seven rows use the original crop without our preprocessing.

每格为 **英数编辑数 / 严格编辑数**，越小越好。每档 1,173 个英数字符、1,237 个非空白字符。七行均直接读取原图，不使用本项目的预处理。

<!-- shared:start -->

| Raw / 原图 | 100% | 75% | 50% |
| --- | ---: | ---: | ---: |
| PP-OCRv5 | 201 / 221 | 306 / 330 | 276 / 302 |
| Windows OCR | 22 / 47 | 41 / 67 | 1136 / 1198 |
| Tesseract.js | 1 / 11 | 58 / 74 | 677 / 726 |
| PaddleOCR-VL-1.8 | 0 / 11 | 0 / 9 | 13 / 34 |
| GLM-OCR | 0 / 12 | 0 / 14 | 1111 / 1207 |
| Qwen3-VL-2B | 65 / 80 | 220 / 245 | 1786 / 1922 |
| Gemini Neon | 0 / 0 | 0 / 0 | 0 / 0 |

<!-- shared:end -->

## Cross-checking · 多引擎联合核对

Across all scales, PP-OCRv5 with line retries needed 112 alphanumeric edits. Cross-checking with automatically prepared GLM-OCR and PaddleOCR-VL-1.8 readings reduced this to 97. Starting with GLM-OCR auto and checking against PP-OCRv5 with retries and unscaled PaddleOCR-VL-1.8 changed 41 edits to 42. The primary reading matters.

三档合计，以 PP-OCRv5 加行重读为主，使用自动选图后的 GLM-OCR 和 PaddleOCR-VL-1.8 交叉核对，英数编辑数从 112 降到 97。以 GLM-OCR 自动选图为主，使用 PP-OCRv5 加重读和原图 PaddleOCR-VL-1.8 核对，编辑数从 41 增至 42。联合核对的收益取决于主引擎。

Run `python benchmarks/render.py --check` to check the charts and paired counts. Only aggregates are published. This check does not rerun OCR.

运行 `python benchmarks/render.py --check` 可检查图表和分组计数。此次只公开汇总数据，检查命令不会重新运行 OCR。
