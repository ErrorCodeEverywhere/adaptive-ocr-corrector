# 0.24 · English OCR on new sources / 新来源英文 OCR 验证

> Historical protocol. Earlier source revisions are identified for provenance and are not bundled here.

[English README](../README.md) · [中文版](../README.zh-CN.md) · [Paired distances](independent.json)

The recognizers and routing rules were frozen at 0.23.0a1 (historical revision `3652e73b95a2a823cc4c93cd9ee14b5926a6c32a`). This milestone adds evaluation code and results. The test asks how much the existing workflow adds beyond two simple preprocessing controls. A score change from the earlier 500 passages may reflect different text, fonts and margins.

本轮冻结 0.23.0a1 的识别与路由逻辑。0.24 的变更集中在验证及结果展示。比较同一张图、同一个引擎的不同输入方式，可以判断软件比单纯放大多做了什么。旧回归集的材料、字体和边距不同，不能将两批总分之差当成版本提升。

## Findings / 主要结果

**On this test, GLM-OCR with 2× enlargement and a 32 px border matched Accurate on all 1,500 images.** Against 2× enlargement alone, the difference was +0.0036 percentage points, or 11 fewer alphanumeric edits.

**本次 1,500 张图上，GLM-OCR 放大两倍并加 32 像素白边，与准确模式的输出逐张相同。** 相比只放大，准确模式少了 11 次英数编辑，综合正确率提高 0.0036 个百分点。

| GLM input or policy / 输入或策略 | Character edits / 英数编辑数 | Accuracy / 英数正确率 | Exact crops / 全对 | Strict accuracy / 严格正确率 |
| --- | ---: | ---: | ---: | ---: |
| Raw / 原生 | 9,116 | 97.0024% | 1,125 | 96.5179% |
| 2× only / 只放大 | 120 | 99.9605% | 1,470 | 99.6542% |
| 2× + pad / 放大加边 | 109 | 99.9642% | 1,479 | 99.6631% |
| Accurate / 准确模式 | 109 | 99.9642% | 1,479 | 99.6631% |

The estimated 95% interval for the overall gain over 2× alone was −0.0017 to +0.0093 percentage points. Twelve images improved, four worsened and 1,484 tied on edit count. Three previously exact images acquired an error. At 50% scale the gain was +0.0109 points. At 100% the original GLM reading needed 36 edits, compared with 39 after review. Fast, Balanced and Accurate requested 1,500, 2,631 and 3,232 full-image readings respectively. Neither extra calls nor spelling review changed the text after padding. This does not test learned vocabulary.

相比只放大，综合提升的 95% 区间为 −0.0017 到 +0.0093 个百分点，包含零。12 张改善、4 张退化、1,484 张编辑数持平，3 张原本全对的图出现了错误。50% 档提高 0.0109 个百分点。原尺寸 GLM 原生有 36 次编辑，复核后为 39 次。三种模式请求的整图读数分别为 1,500、2,631 和 3,232 份，加边后的文字没有因拼写复核或多引擎核对而改变。本次未测长期词库学习。

## Selection and reference text / 样本与参考答案

| Family / 类别 | Passages / 段数 | Source units / 来源单元 | Text and rendering / 文字与渲染 |
| --- | ---: | ---: | --- |
| Rust | 150 | 102 | [The Rust Programming Language](https://doc.rust-lang.org/book/print.html), section anchors, Segoe UI 18 px |
| SQLite | 150 | 150 | [SQLite documentation](https://www.sqlite.org/download.html), archive 3550000, HTML pages, Arial 18 px |
| Astronomy / 天文 | 100 | 29 | [OpenStax Astronomy 2e](https://github.com/openstax/osbooks-astronomy/tree/dff6acf8df597ceda73985308f838ed38417a606), module paragraphs, Georgia 18 px |
| UI strings / 界面文案 | 100 | 9 | [VS Code extensions](https://github.com/microsoft/vscode/tree/dc6e0ed014772e6a32e778abb24be0316dc4cf9b/extensions), English localization strings, Segoe UI 15 px |

The sample was selected deterministically by sorting source identifiers and eligible text hashes, then rotating across sources within each family. We filtered for English prose (165–320 normalized letters and digits) or shorter UI strings (42–155). We excluded registered source URLs, previously recorded normalized text and image hashes, and duplicates within the new set. This is a holdout from this project's development corpus. Public material may have appeared in model training. The four source families are not an estimate of all real-world input.

参考文字来自源文件，未通过 OCR 生成。候选段落按固定哈希排序，在各类别内部轮流抽取。正文要求归一化后有 165 至 320 个英数字符，界面文案为 42 至 155 个。已排除旧记录中的来源链接、归一化文本及图片哈希，组内不重复。这只能确认相对于本项目登记的开发集独立，不能排除公开材料已进入模型训练语料。290 个来源单元是网页、章节或扩展文件，未将它们视为 290 个独立网站。

Chrome rendered the extracted text in fixed single-column layouts. We checked each rendered string against its source before capture. Half of each family has zero CSS padding and half has 12 CSS pixels on each side. The 100%, 75% and 50% groups use device scale factors 1, 0.75 and 0.5 with identical layout bounds. These are re-rendered screenshots, including the UI strings. They do not measure application window layout, cameras, scanned PDFs, handwriting, tables, code execution or Chinese OCR.

统一排版后逐段核对可见文字，再用 Chrome 在三档设备像素比例下截图。每类各半数无额外留白，另一半每边保留 12 个 CSS 像素。各档保持相同的内容和裁切位置。界面组是公开软件文案的重新渲染，不能代表真实应用窗口的阅读顺序。两种原始边距组的段落不同，边距分组仅供描述。固定放大后加边的实验才是同图对照。

## What the columns measure / 各列含义

1. **Raw / 原生** uses one pass on the original crop at that scale, with no project-level resize, added margin, language correction or retry. The underlying recognizer still performs its own standard processing.
2. **2× only / 只放大** doubles both dimensions using bicubic interpolation. It does not add pixels around the edges, use a vocabulary or run a second engine.
3. **2× + pad / 放大加边** adds 32 white pixels on each edge of that exact enlarged frame. It still uses one OCR pass.
4. **Auto / 自动处理** uses the profile chosen before scoring. GLM and Qwen use the third input followed by the existing English review. PaddleOCR-VL retains the native frame and includes the conservative formatting preview. PP-OCRv5 may select another frame and retry lines. Windows and Tesseract.js are supplementary comparisons. Their Auto column allows a second engine, the local Paddle line reader. Their single-engine results are reported separately.
5. **Accurate / 准确模式** uses the frozen routing policy on the same four local engine results (GLM, PP-OCRv5, VL and Qwen). Each reader's response is reused when a strategy requests it. A request count is not a latency measurement. Fast and Balanced are included in the numerical archive. No English suggestions were approved by a human and no persistent learning database was used.

原生、只放大、放大加边三组各做一次整图识别，没有额外校对或第二个引擎。Auto 包括各引擎已有的自动处理。Windows 和 Tesseract.js 的 Auto 允许调用 Paddle 行模型，另保留不重读的成绩。准确模式使用四个本地引擎已保存的同图读数，按需交叉核对。原图首读和自动模式使用相同像素时复用结果。未调用云端智能体、人工确认记录或私人词库。本轮不测长期学习。

## Models and scoring / 模型与计分

Tested models were PP-OCRv5 mobile detection with English recognition, GLM-OCR Q8_0, Qwen3-VL-2B-Instruct Q8_0, and PaddleOCR-VL-1.8 GGUF. See the [model hashes and prompts](../skills/ocr-context-corrector/references/vision-models.json). Local llama.cpp b13171 used Vulkan, 16 slots, 2,048 context tokens per slot, seed 42, temperature zero and a limit of 384 output tokens. The supplementary readers were Windows Media OCR en-US and Tesseract.js 6.0.1 English LSTM, single block at 150 DPI. The vision test measures text recognition on crops, not full-document parsing.

Each scale contains 101,371 alphanumeric reference characters or 104,878 characters when keeping case and punctuation but removing spaces. The total of 304,113 alphanumeric characters repeats 500 passages at three scales. Sum per-image Levenshtein distances, then divide by the sum of reference lengths. The main metric uses NFKC, case folding, ASCII letters and digits only. The strict metric removes only whitespace. Accuracy is one minus this error rate, floored at zero. Long repetitions and incomplete output remain in the sample. An exact passage requires zero edits at the selected metric. All differences are computed before rounding.

每档 101,371 个英数字符，严格口径 104,878 个非空白字符。三档合计 304,113 个计分字符，仍只有 500 段不同文字。各图分别计算编辑距离，合计后除以总参考字符数。主指标在 NFKC 和大小写折叠后只保留 ASCII 英数字符。严格指标仅去空白。正确率为 1 减错误率，图中最低为零。空白、重复及达到长度上限的输出均保留。按未舍入结果计算百分点变化。按家族分层、按来源单元配对重抽样 2,000 次，同一单元三档尺寸一起抽取。区间只反映这批来源单元中的波动。

## Rebuild / 复核

The source package contains counts and hashes only. The original works retain their own terms. The book material comes from OpenStax, Rice University, [Astronomy 2e](https://openstax.org/details/books/astronomy-2e), [source license](https://github.com/openstax/osbooks-astronomy/blob/dff6acf8df597ceda73985308f838ed38417a606/LICENSE). The study used extracted paragraphs with normalized whitespace and new formatting. It does not include the book in the software distribution.

运行以下命令可用公开计数重建并检查图表。不会下载权重或执行识别。原文、图片和模型响应不在源码包内。

~~~sh
python benchmarks/render.py
python benchmarks/render.py --check
~~~
