# 0.41 · Prose review and quotation marks / 正文复核与引号

[Later live six-engine results / 后续六引擎实测](six41.md) · [Usage / 用法](../skills/ocr-context-corrector/references/mixed-page.md#small-text-and-quotes) · [Paired counts / 同图计数](prose41.json)

The most visible change is which pages get flagged. With Tesseract.js, unflagged discrepancies fell from 44 to 22, while the total number of review requests rose by 28. With Windows OCR, unflagged discrepancies fell by 29 and review requests rose by 31. Quote previews improved one Tesseract.js image and five Windows images. Neither engine changed an originally straight quote in our 36 straight-quote controls.

这次变化主要体现在复核筛选上。Tesseract.js 的漏报从 44 张减到 22 张，Windows OCR 从 72 张减到 43 张。两者分别多提示了 28 张和 31 张。引号预览分别改善了 1 张和 5 张。36 张直引号对照图中没有发生预览误改。

## Live reads / 实机读取

Each engine processed the same 144 inputs separately. We held out 12 more paragraphs each from the [R manual](https://cran.r-project.org/doc/manuals/r-release/R-intro.html) and [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) and authored 12 two-column pages. Each two-column page was rendered with straight and curly quotes, giving 48 original images representing 36 distinct passages or pairs. Every image appears at 100%, 75% and 50%. Fonts and subjects overlap prior work. The results are specific to English excerpts and this hardware.

每个引擎分别处理相同的 144 张图。来源为新选的 24 个网页段落和 12 页自制双栏文字。双栏每页分别排成直引号和弯引号，得到 48 张原尺寸图片。每张按原尺寸、75% 和 50% 测试。两种引号和三档清晰度复用内容。样本不代表全部英文场景。

| Reader / 引擎 | Mode / 模式 | Accuracy / 正确率 | Exact / 全对 | Review / 复核 | Exact flagged / 全对仍提示 | Missed / 漏报 | Seconds / 秒 |
|---|---|---:|---:|---:|---:|---:|---:|
| Tesseract.js | Direct | 64.329% | 12 | — | — | — | 19.41 |
| Tesseract.js | 0.40 | 95.642% | 69 | 47 | 16 | 44 | 28.46 |
| Tesseract.js | 0.41 | 95.645% | 70 | 75 | 23 | 22 | 28.37 |
| Windows OCR | Direct | 64.698% | 9 | — | — | — | 1.21 |
| Windows OCR | 0.40 | 77.759% | 27 | 49 | 4 | 72 | 3.52 |
| Windows OCR | 0.41 | 77.808% | 29 | 80 | 8 | 43 | 3.41 |

Direct is one original-size reading. The smart policies include preprocessing and routing using only the named engine. Their raw text and crop boxes matched on every paired image. We rotated execution order for one warm run per image and configuration. Time includes preprocessing, local recognition and page handling. It excludes file decoding and engine startup. The small time differences between versions do not establish a reliable end-to-end speedup. Direct mode can outperform smart mode on individual inputs, including Windows OCR on the pooled 100% group.

原图直读使用输入尺寸。按需模式只配置表中指定的单个引擎，包含预处理和分区。两版原始读数与区域坐标逐图一致。每张图片每种配置预热后各跑一次，轮换顺序，不计文件解码和引擎启动。这次耗时略降，仍不足以证明整体提速。Windows 原尺寸组直接读图的字符正确率略高于按需模式。

We use NFC, remove whitespace and keep case and punctuation. Accuracy is one minus total character edit distance divided by total reference length. An image is exact if this distance is zero. A miss is an image with any difference and no page review flag. Review flags are recommendations to check an image. They do not guarantee that a particular discrepancy was located. Original engine reads have no comparable page-review policy.

按 NFC 规范化后只去除空白，保留大小写和符号。正确率用 1 减去总编辑距离与参考字符总数之比。漏报指存在字符差异却没有触发页面复核。触发提示也不能保证已定位具体错字。原图直读没有同口径的页面复核决策。

## Saved-call replay / 存档回放

During the earlier run, local Windows application control blocked a dependency of the GLM-OCR and Qwen runtime. We replayed the stored engine calls from the [1,500-image study](validation39.md) and the [162-image follow-up](clean40.md). The replay verifies each input digest, reader, mode, pixel signature, crop position and raw reading. Earlier failure examples informed development. We did not use the answers to select a reading at inference.

在本次早期测试中，Windows 应用控制阻止 GLM-OCR 和 Qwen 运行环境加载依赖。本轮使用旧记录逐次回放这两个模型，检查图片哈希、引擎、调用模式、裁剪像素、区域坐标和原始文本。两组都已参与开发，不能当作本轮新模型实测。

| Group / 组别 | 0.40 | 0.41 | Review / 复核 | Misses / 漏报 |
|---|---:|---:|---:|---:|
| All / 原 1,500 张 | 99.358% | 99.390% | 720 → 898 | 384 → 305 |
| Prose / 其中正文 900 张 | 99.721% | 99.721% | 416 → 540 | 94 → 69 |
| Two columns / 其中双栏 300 张 | 97.950% | 98.105% | 4 → 58 | 290 → 236 |
| Follow-up / 另 162 张 | 99.781% | 99.781% | 106 → 124 | 11 → 8 |

In the original 900 prose inputs, 0.41 flagged all four previously missed alphanumeric differences. It also flagged 99 extra exact images. Half-size prose misses dropped from 34 to 10. Quote previews improved 47 of 300 two-column images with no regressions. The 100%, 75% and 50% subsets improved on 32, 15 and zero images respectively. At half size the first quotation mark was often too small to distinguish.

旧正文中有 4 张漏报涉及英数字符，本次均收到复核提示。额外 99 张本来全对的正文也被标记。半尺寸正文漏报从 34 降至 10。旧双栏中 47 张改善，分别有 32 张原尺寸、15 张 75% 和 0 张半尺寸。半尺寸下的引号通常缺少足够笔画，程序保留原文。

For a separate software timing check, the 90 prose inputs from the earlier timing sample ran six paired passes with alternating order. We excluded the first pass and summed the median per image for the remaining five. The page path with cached reader responses took 78.86 ms in 0.40 and 55.66 ms in 0.41. This excludes model inference, file decoding and image hashing. It measures CPU work around a saved reader response. It cannot stand in for the time to process a screenshot.

旧计时样本的 90 张正文另测纯软件开销。每张两版交替跑六轮，去掉首轮，取余下五轮的中位数并求和。排除模型推理、文件解码和像素哈希后，耗时从 78.86 毫秒降到 55.66 毫秒。这个数据只衡量使用已存读数时的页面处理，不能推算实际模型速度。
