# 0.41 · Six local OCR engines / 六引擎同图实测

> Historical protocol. Earlier source revisions are identified for provenance and are not bundled here.

[English README](../README.md) · [中文主页](../README.zh-CN.md) · [Counts / 计数](six41.json) · [Windows setup / 本地环境](../skills/ocr-context-corrector/references/vision.md#windows-runtime)

We tested each engine on the same 144 images with four configurations. All 3,456 image and configuration pairs ran locally. The best direct score in this set was PaddleOCR-VL-1.8 at 95.089%. The best 0.41 score was PaddleOCR-VL-1.8 at 98.646%, with 113 of 144 images matching exactly after whitespace removal. The ranking applies to these English passages and two-column layouts.

本次在同一批 144 张图上分别运行六个引擎和四种配置，共 3,456 次。每次只配置对应的一个引擎。原图最高分为 PaddleOCR-VL-1.8 的 95.089%。0.41 最高分为 PaddleOCR-VL-1.8 的 98.646%，其中 113 张忽略空白后逐字符全对。样本只覆盖英文正文与双栏引号。

## Matched results / 结果

| Reader / 引擎 | Direct / 原图 | 2× only / 仅放大 | 0.40 | 0.41 | vs direct (pp) | vs 2× (pp) | vs 0.40 (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 77.756% | 96.232% | 98.449% | 98.498% | +20.742 | +2.266 | +0.048 |
| Tesseract.js | 64.329% | 84.017% | 95.642% | 95.645% | +31.316 | +11.628 | +0.003 |
| PaddleOCR-VL-1.8 | 95.089% | 95.017% | 98.626% | 98.646% | +3.557 | +3.630 | +0.021 |
| PP-OCRv5 | 83.931% | 84.943% | 98.014% | 98.063% | +14.132 | +13.120 | +0.048 |
| Windows OCR | 64.698% | 78.561% | 77.759% | 77.808% | +13.110 | -0.753 | +0.048 |
| Qwen3-VL-2B | 77.732% | 96.146% | 98.315% | 98.370% | +20.638 | +2.224 | +0.055 |

Differences are percentage points, calculated before rounding. Direct reads the original pixels. The 2× control resizes the image using bicubic interpolation and sends it directly to the same engine, without adding margins or running the page policy. Both version columns use smart page mode, which may crop, enlarge, pad and review readings. The change from the original image to smart mode includes preprocessing. No agent ran in the scoring loop.

差值按未四舍五入的正确率计算，单位是百分点。原图使用输入尺寸，2× 只做双三次插值放大，不加白边。两个版本都使用同一个指定引擎的按需分区，可能包含裁剪、放大、留白和文字预览。直接读图与按需处理间的差异包含预处理收益，不能单独归给 Skill 指令。

### 100%

| Reader / 引擎 | Direct | 2× | 0.40 | 0.41 | 0.41 exact / 48 |
|---|---:|---:|---:|---:|---:|
| GLM-OCR | 95.856% | 97.368% | 98.270% | 98.353% | 35 |
| Tesseract.js | 86.790% | 87.060% | 98.518% | 98.518% | 36 |
| PaddleOCR-VL-1.8 | 96.374% | 96.540% | 98.581% | 98.601% | 43 |
| PP-OCRv5 | 86.676% | 86.656% | 97.980% | 98.063% | 26 |
| Windows OCR | 97.783% | 97.928% | 97.513% | 97.617% | 20 |
| Qwen3-VL-2B | 94.944% | 96.519% | 98.166% | 98.270% | 34 |

### 75%

| Reader / 引擎 | Direct | 2× | 0.40 | 0.41 | 0.41 exact / 48 |
|---|---:|---:|---:|---:|---:|
| GLM-OCR | 96.467% | 95.835% | 98.902% | 98.964% | 33 |
| Tesseract.js | 85.081% | 86.189% | 97.980% | 97.990% | 33 |
| PaddleOCR-VL-1.8 | 95.234% | 95.659% | 99.119% | 99.161% | 38 |
| PP-OCRv5 | 84.936% | 86.707% | 98.684% | 98.746% | 27 |
| Windows OCR | 92.261% | 95.959% | 95.825% | 95.866% | 9 |
| Qwen3-VL-2B | 90.147% | 96.819% | 98.798% | 98.860% | 31 |

### 50%

| Reader / 引擎 | Direct | 2× | 0.40 | 0.41 | 0.41 exact / 48 |
|---|---:|---:|---:|---:|---:|
| GLM-OCR | 40.945% | 95.493% | 98.177% | 98.177% | 31 |
| Tesseract.js | 21.115% | 78.802% | 90.427% | 90.427% | 1 |
| PaddleOCR-VL-1.8 | 93.659% | 92.851% | 98.177% | 98.177% | 32 |
| PP-OCRv5 | 80.180% | 81.465% | 97.379% | 97.379% | 15 |
| Windows OCR | 4.051% | 41.794% | 39.940% | 39.940% | 0 |
| Qwen3-VL-2B | 48.104% | 95.099% | 97.980% | 97.980% | 28 |

At 50%, direct Windows OCR returned no text on 30 of 48 images. GLM-OCR hit the token limit on three direct inputs and Qwen did so on two. These outputs count in full, including insertions. On this set Windows OCR with enlargement alone beat the 0.41 smart path by 0.753 percentage points overall. For plain web paragraphs alone GLM-OCR with 0.41 scored 99.924%. The highest overall score came from PaddleOCR-VL-1.8.

半尺寸组 48 张图中，Windows 原图直读有 30 张没有返回文字。GLM 有 3 张、千问有 2 张原图直读达到输出上限。空读、截断和多余字符都计入主分数。Windows OCR 在整组仅放大时比 0.41 按需模式高 0.753 个百分点。单看网页正文，GLM-OCR 搭配 0.41 达到 99.924%。按需模式的收益因引擎和版式而异。

## Time / 耗时

| Reader / 引擎 | Direct (s) | 2× (s) | 0.40 (s) | 0.41 (s) | 0.41 median (ms) | 0.41 P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 17.27 | 20.93 | 30.13 | 28.43 | 179.661 | 247.567 |
| Tesseract.js | 28.07 | 40.16 | 40.51 | 40.27 | 258.923 | 445.936 |
| PaddleOCR-VL-1.8 | 21.08 | 25.95 | 36.30 | 35.34 | 244.396 | 352.203 |
| PP-OCRv5 | 123.78 | 144.77 | 142.37 | 129.59 | 856.022 | 1514.99 |
| Windows OCR | 1.63 | 3.56 | 4.57 | 4.54 | 30.798 | 41.385 |
| Qwen3-VL-2B | 31.71 | 35.59 | 43.05 | 42.41 | 287.702 | 374.779 |

Each engine was initialized once. We warmed it on a separate line and rotated the order of the four configurations across images. Each timed pair ran once with no reuse of saved calls. The timer includes resizing, routing, inference and trace collection, excluding startup, input decoding and output writes. A single pass cannot establish small speed differences. Another OCR workload ran on this machine during part of the test. These times describe that run only. Do not use them to rank engines.

每个引擎启动后先用单独的图片预热。每张图轮换四种配置的执行顺序，每种各测一次，不复用调用。计时包含图像处理、路由、推理和记录调用，不含初始化、文件解码和写盘。部分计时与本机其他 OCR 工作重叠。耗时只记录本次实际运行情况，不用于引擎速度排名，小幅差异也不能证明稳定提速。

## Gains and regressions / 改善与退步

| Reader / 引擎 | Exact / 144 | Better vs direct | Worse vs direct | Better vs 2× | Worse vs 2× | Better vs 0.40 | Worse vs 0.40 |
|---|---:|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 99 | 90 | 6 | 65 | 7 | 6 | 0 |
| Tesseract.js | 70 | 128 | 4 | 79 | 15 | 1 | 0 |
| PaddleOCR-VL-1.8 | 113 | 62 | 7 | 73 | 8 | 3 | 0 |
| PP-OCRv5 | 68 | 90 | 16 | 84 | 9 | 5 | 0 |
| Windows OCR | 29 | 116 | 9 | 31 | 52 | 5 | 0 |
| Qwen3-VL-2B | 93 | 127 | 6 | 77 | 9 | 6 | 0 |

Better and worse count images where 0.41 produced fewer or more edits than the named comparator. The exact column counts 0.41 images with zero edits. These counts may move in the opposite direction to pooled accuracy if a few images have very large errors.

改善和退步按单张图的字符编辑距离判断。个别长串重复输出可能主导总错误数，因此也列出整图全对数。

| Reader / 引擎 | Review 0.40 | Review 0.41 | Missed 0.40 | Missed 0.41 | Exact but flagged 0.41 | 0.41 model calls |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 30 | 64 | 45 | 26 | 45 | 388 |
| Tesseract.js | 47 | 75 | 44 | 22 | 23 | 396 |
| PaddleOCR-VL-1.8 | 32 | 58 | 28 | 15 | 42 | 388 |
| PP-OCRv5 | 31 | 61 | 59 | 37 | 22 | 388 |
| Windows OCR | 49 | 80 | 72 | 43 | 8 | 426 |
| Qwen3-VL-2B | 30 | 57 | 48 | 35 | 41 | 388 |

A miss is a non-exact image without a review flag. A flag can identify a risk without locating every error. The call count includes regions and retries. Preview changes keep the original reading available.

漏报指存在字符差异但没有触发页面复核。复核提示并不证明已定位所有错误。调用次数包含分区和重读。

| Reader / 引擎 | Prose / 正文 | Straight quotes / 直引号 | Curly quotes / 弯引号 | Direct empty | Direct truncated | Direct repeated |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 99.924% | 96.575% | 94.263% | 0 | 3 | 1 |
| Tesseract.js | 96.806% | 92.517% | 93.761% | 0 | 0 | 0 |
| PaddleOCR-VL-1.8 | 99.818% | 96.531% | 95.702% | 0 | 0 | 0 |
| PP-OCRv5 | 99.505% | 96.313% | 93.586% | 0 | 0 | 0 |
| Windows OCR | 75.662% | 83.268% | 81.610% | 30 | 0 | 0 |
| Qwen3-VL-2B | 99.833% | 96.553% | 93.870% | 0 | 2 | 1 |

Empty, truncated and repeated direct outputs stay in the score. The last three counters can overlap. The two-column cases share text in the two punctuation styles.

## Reproduction and limits / 复现与限制

The [earlier 0.41 study](prose41.md) supplied the frozen 48 original images. There are 24 webpage excerpts from the [R manual](https://cran.r-project.org/doc/manuals/r-release/R-intro.html) and [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html), plus twelve authored two-column layouts rendered twice, once with straight quotes and once with curly quotes. The original and its 75% and 50% Lanczos resamples share content. The reference is the source or visible DOM text. No OCR is used to generate it. This rerun is a comparison on known data, not a new holdout. It cannot establish performance for tables, Chinese, handwriting or phone photos.

本次沿用原 0.41 的 48 张原尺寸图，包含 24 段网页材料、12 份双栏案例各两种引号。参考答案来自可见网页文字或排版原文。每张图测原尺寸、75% 和 50%，三档共享文字。旧图重测有利于横向比较，不能据此推断表格、中文、手写或相机拍摄效果。

After NFC normalization and whitespace removal, each scale contains 9,652 reference characters. Accuracy is one minus the sum of Levenshtein distances divided by the total reference length of 28,956. Capitalization, order, symbols, extra text and omissions count. The test compares 0.40.0a1 at 6cbae27 (historical revision `6cbae278eb8db7ba0e31de85871ecea82ae4dda7`) with 0.41.0a1 using the same reader and runtime to isolate page handling. The older policy was loaded separately. The new launcher handled the signed executable for both. No weights were changed.

The PP-OCRv5 CPU test used the separate PaddlePaddle 3.2.2 environment with four CPU threads for all four configurations. An initial warm-up with PaddlePaddle 3.3.1 failed in oneDNN before any measurements were recorded. Both smart versions produced identical raw readings for each engine across all 144 images. The small accuracy gains over 0.40 come from punctuation previews. Changes in review policy affect the flag counts. These timings do not establish a general speed ranking across hardware.

PP-OCRv5 使用独立的 PaddlePaddle 3.2.2 CPU 环境，四种配置都使用四线程。先前的 3.3.1 环境在预热时遇到 oneDNN 兼容错误，没有计入成绩。六个引擎逐图对照，两版按需模式的原始读数相同。相较 0.40，字符正确率的小幅提升来自引号预览。复核策略则改变了提醒和漏报数量。

The Windows x64 Vulkan single-file runtime was [ggml-org's llama app](https://github.com/ggml-org/llama-install.sh) b13219. Its Authenticode publisher was Hugging Face on this machine. GLM-OCR, Qwen3-VL-2B and PaddleOCR-VL-1.8 used the [pinned GGUF pairs](../skills/ocr-context-corrector/references/vision-models.json). The remaining engines were PP-OCRv5 mobile detection with English mobile recognition on CPU, Windows Media OCR with English data, and Tesseract.js with English data. The signed runtime supports the three vision profiles and is separate from PP-OCRv5.

每档 9,652 个参考字符，合计 28,956 个。按 NFC 规范化后去除空白，保留大小写和标点，计算总编辑距离与参考长度的比值并用 1 减去该比例。0.40 与 0.41 各用自己的页面逻辑，共用同一运行环境与模型文件。三个视觉模型使用新的 Windows 签名单文件程序，其余三个引擎独立运行。

Regenerate the bilingual charts with `python benchmarks/render.py`. Verify them with `python benchmarks/render.py --check`. The original images, per-image readings, local paths and executables are excluded from the source distribution. The earlier two-engine study remains available for comparison.
