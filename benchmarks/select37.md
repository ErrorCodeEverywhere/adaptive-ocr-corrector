# 0.37.0a1 · Selective page splitting / 按需页面分区

[Usage / 用法](../skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting) · [Aggregates / 汇总数据](select37.json)

Use `--page --smart` to try the selector. It checks page geometry before spending model calls on separate regions. Full segmentation remains available with `--page`. The table compares three page policies with the same two local readers available to each policy, GLM-OCR and Qwen3-VL-2B. All three include automatic routing. These results cannot isolate a gain over raw OCR or a gain from agent instructions alone.

三种策略共用本机 GLM-OCR 和 Qwen3-VL-2B 自动路由。每张图都测整图、完整分区和按需分区。这里衡量的是页面处理策略的差异，不能据此推断相对原生 OCR 的提升，也不能单独归功于 Skill。需要逐区明细时仍可用 `--page`。

## Paired results / 同图对比

Each cell follows 0.35 whole → 0.36 full segmentation → 0.37 selective segmentation. 每格依次为 0.35 整图、0.36 完整分区、0.37 按需分区。

| Set / 组别 | Images / 图片 | Edits / 英数字符错误 | Including symbols / 含符号正确率 | Calls / 模型调用 | Seconds / 总秒数 |
|---|---:|---:|---:|---:|---:|
| Held out / 留出 | 48 | 672 → 588 → 224 | 92.84% → 94.15% → 97.68% | 48 → 223 → 177 | 12.52 → 16.56 → 16.62 |
| Tuning / 调整 | 81 | 739 → 437 → 3 | 95.05% → 97.07% → 99.79% | 81 → 592 → 341 | 26.28 → 40.67 → 33.40 |
| Regression / 回归 | 99 | 46 → 21 → 0 | 94.00% → 98.41% → 95.75% | 104 → 1,009 → 447 | 41.20 → 66.02 → 52.68 |

The held-out set contains eight new two-column layouts and eight other Git manual excerpts. The 48 inputs are 16 pages at 100%, 75% and 50%. With 10,515 reference alphanumerics, the three policies scored 93.609%, 94.408% and 97.870%. Against full segmentation, 13 images improved, 35 tied and none lost on this metric. Git excerpt errors went from 2 to 0. Two-column errors fell from 586 to 224. The remaining seven failures came from three layouts where a line appeared in the wrong order. Six lacked a review flag. On one half-size page, whole OCR had the correct order and both segmentation strategies lost it. Check the image even if no warning appears.

留出组有 8 张新双栏页和 8 张 Git 手册摘录，各测三档，共 10,515 个英数字符。按需模式相较完整分区提高 3.46 个百分点，其中 13 张改善，35 张持平。Git 摘录从 2 个错误降到 0，双栏页从 586 个降到 224 个。全部剩余错误来自 3 种版式的 7 张图，主要是左栏末行移到了右栏之后。6 张没有触发复核提示。其中一张半尺寸图直接整读顺序正确，两个分区模式都读错了。重要内容仍需对照原图。

## Scope and scoring / 范围与计分

- The tuning set contains 18 authored pages and nine Git manual excerpts. Twelve of 18 narrow-gutter images initially missed segmentation. After the rule changed, errors fell from 291 to 3 on this set. Only the held-out pages were reserved for the final check. They use related rendering methods, so they provide limited evidence about new domains.
- The [regression set](mixed36.md) repeats the 33 earlier pages at three sizes. All 24 two-column inputs kept their alphanumeric gains. The two SQLite regressions disappeared. Whole-image readings introduced formatting such as Markdown table delimiters. The symbol-sensitive score fell 2.67 percentage points relative to full segmentation. Fixed-reader regression results use saved reads matched to crop inputs. PP-OCRv5, Windows OCR, PaddleOCR-VL and Qwen alone lost accuracy against full segmentation. Only adaptive routing was timed and evaluated on the two newer sets.
- Accuracy is one minus summed character edit distances divided by summed reference lengths. The primary score keeps ASCII letters and digits after NFKC and case folding. The second uses NFC and removes whitespace only. Reference strings come from authored text or document source, in intended reading order. The selector sees pixels only. The source images and per-image readings stay local.
- Time covers one warm run per policy and image, rotating order. It excludes startup and file decoding. Fewer calls did not reliably save time. On the held-out set the two segmentation times differed by 0.06 s, too little to draw a speed conclusion. All three selective runs took longer than whole OCR.

调整组的 18 张自制页面和 9 张 Git 摘录用于改规则。最初漏判 12 张窄栏图，调整后该组错误从 291 个降到 3 个。这一组不能用来估计泛化效果。留出组在规则确定后单独测试，排版方法仍与调整组相近。

回归组复用了 0.36 的 33 页。24 张双栏图保住了原有的英数字符收益，两张 SQLite 摘录的退步也已消除。整图读取有时会多出 Markdown 表格符号，因此计入符号和大小写后，正确率比完整分区低 2.67 个百分点。固定引擎按裁剪输入回放存档，部分引擎有退步。新增两组只测了自动模式。

按总编辑距离除以参考字符总数，再用 1 减去该比例。主指标忽略大小写，只计英文字母和数字。另一项仅去掉空白。参考文本取自排版原文或文档源码，模型只接收图片。每张图每种策略预热后计时一次，轮换运行顺序，排除启动和文件解码时间。留出组耗时差约 0.06 秒，无法认定有提速。三组按需模式均慢于整图。
