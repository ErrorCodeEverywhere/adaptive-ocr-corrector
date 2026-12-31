# 0.39 · Independent English OCR evaluation / 英文独立验证

> Historical protocol. Earlier source revisions are identified for provenance and are not bundled here.

[Reproduction / 复现步骤](study39/README.md) · [Frozen protocol / 预先锁定的方案](study39/protocol.md) · [Counts / 汇总计数](validation39.json) · [Source manifest / 来源](study39/sources.json)

0.39 evaluates the readers from 0.37 (historical revision `111c64879f525219cdc3cfa5dc2f4d53f33205d5`) and 0.38 (historical revision `3e1dcbd94abd80c5a3913b4e6a984da291dad9be`). Its packaged reader is identical to 0.38 apart from version metadata. We froze the input list, references and reader code before inference. No feedback, manual corrections or reference text went to the readers.

0.39 是验证版本，识别逻辑沿用 0.38。先锁定输入、参考答案和代码，再逐图识别。测试没有使用项目历史、人工修正或用户私有资料。直接读图与自动模式的差距包含放大、分区、引擎选择和额外调用，不能单独归因于 Agent Skill。

## What changed / 结论

On this mix of sources, 0.38 gained 9.165 percentage points over direct GLM-OCR and 2.394 points over GLM-OCR with enlargement and a border. It gained 0.100 points over 0.37, with a paired 95% interval from −0.009 to +0.205 points. That small lead is uncertain. The number of exact images dropped from 885 to 883. The warmed runs took 48.15 s and 47.84 s for the two smart versions. A single run gives little evidence of a speed difference.

For ordinary excerpts, padded GLM matched both smart readers at 99.721% and was simpler. On two-column images the new reader improved the boundary check, yet only seven of 300 images matched every character. On tables, extra HTML dominated the edit count. At half size, 71 of 100 table images included full HTML markup, accounting for much of the drop in the pooled score. Review the actual output format before using the results for extraction.

0.38 比 GLM 原图高 9.165 个百分点，比简单放大加边高 2.394 个百分点。相对 0.37 的优势为 0.100 个百分点，配对区间跨过零，无法确定这种小幅提升能否稳定复现。完全正确的图片从 885 张降至 883 张。两版计时相差约 0.31 秒，本轮不足以证明谁更快。

正文用 GLM 放大加边就能达到 99.721%，与两个按需版本持平。双栏的顺序更可靠，但 300 张里只有 7 张逐字符全对。半尺寸表格中 71 张输出完整 HTML 标签，导致主指标显著下降。旧版 96 张综合组的 99.36% 来自不同材料，不能直接与本次 94.43% 比较来判断版本退步。

## Matched results / 同图结果

| Mode / 模式 | 100% | 75% | 50% | All / 合计 | A–Z, 0–9 | Exact / 1,500 |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR direct | 95.125% | 86.767% | 73.899% | 85.264% | 90.534% | 588 |
| Qwen3-VL-2B direct | 95.633% | 90.064% | 44.181% | 76.626% | 77.959% | 215 |
| GLM-OCR 2× + border | 93.667% | 95.008% | 87.429% | 92.035% | 95.970% | 984 |
| 0.37 smart | 97.301% | 98.349% | 87.336% | 94.329% | 97.286% | 885 |
| 0.38 smart | 97.322% | 98.514% | 87.449% | 94.428% | 97.403% | 883 |

The primary metric normalizes text to NFC and removes whitespace. Case, punctuation, omitted text, extra markup and order all count. Accuracy is one minus the sum of edit distances divided by the sum of reference lengths. The historical alphanumeric metric keeps ASCII letters and digits after NFKC and case folding. Each original region appears at three sizes. Figures are grouped by input pipeline, with both readers available to the smart policies. Direct uses the local model's OCR prompt at the input dimensions. GLM 2× adds a 32-pixel white border after bicubic enlargement. The 403,797 scored characters cover 134,599 distinct reference positions repeated three times.

主指标只忽略空白，保留大小写和符号。按总编辑距离除以参考字符总数，再用 1 减去该比例。仅英数列延续历史口径。0.38 有 883 张图在主口径下全对，另有 617 张至少出现一处差异。单张全对率与字符正确率不能互换。

| Source / 来源 | GLM | Qwen | GLM 2× | 0.37 | 0.38 | Exact / 300 |
|---|---:|---:|---:|---:|---:|---:|
| JOSS PDF | 98.689% | 95.617% | 99.658% | 99.658% | 99.658% | 207 |
| R manual | 89.763% | 53.592% | 99.499% | 99.499% | 99.499% | 195 |
| RFC 9110 | 86.629% | 60.862% | 99.979% | 99.979% | 99.979% | 285 |
| Two columns / 双栏 | 96.174% | 89.738% | 98.145% | 97.464% | 97.950% | 7 |
| Tables / 表格 | 42.381% | 82.121% | 51.128% | 67.186% | 67.186% | 189 |

The 300 original-layout regions consist of 100 four-line selections from 18 [JOSS papers](https://joss.theoj.org/about), 100 paragraphs in [An Introduction to R](https://cran.r-project.org/doc/manuals/r-release/R-intro.html) and 100 from [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html). JOSS pages were rasterized at 2.25 pixels per PDF point and compared with their existing text layer. The other two sources used browser screenshots and visible DOM text. These are excerpts, not full pages or camera scans.

The other 200 layouts use two passages from [Pride and Prejudice](https://www.gutenberg.org/cache/epub/1342/pg1342.txt) per two-column image, or three data rows from [NIST's 2022 CODATA listing](https://physics.nist.gov/cuu/Constants/Table/allascii.txt) per table. We varied the fonts, gutters and table rules, including 50 tables with a spanning header. Reading order comes from the layout source. The two-column check tests whether the left tail appears before the first 12 normalized characters of the right paragraph. It passed on 266/300 images for 0.37 and 298/300 for 0.38. The latter had 2 reversals and 0 unresolved cases.

原版式组共 300 个区域，18 篇论文、R 手册和 HTTP 规范各取 100 个片段。论文按每 PDF 点 2.25 像素渲染，参考答案取原生文字层。网页用浏览器截图与可见网页文字对照。另有双栏和物理常数表各 100 个区域，使用真实材料重新排版。75% 和 50% 均由原图按宽高等比例缩小。双栏检查只测左栏末项和右栏起始项的相对顺序。PDF 字符编码、自动换行及原文标点都可能影响比较。

We checked normalized references against 1,136 distinct excerpts from the original 500, the 0.24 set and the page studies through 0.38. No exact matches or shared 60-character alphanumeric sequences appeared between the old and new sets. Some current examples share headings or wording. This test holds out material from project tuning. It does not test whether model pretraining included public documents.

## Paired change / 同图变化

| 0.38 vs. | Δ pp | 95% interval / 区间 | Better / 改善 | Worse / 退步 | Exact lost / 全对变错 | Exact gained / 变全对 |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR direct | +9.165 | +7.748 … +10.658 | 651 | 167 | 88 | 383 |
| Qwen3-VL-2B direct | +17.802 | +14.349 … +21.373 | 1085 | 124 | 27 | 695 |
| GLM-OCR 2× + border | +2.394 | +1.639 … +3.253 | 106 | 179 | 149 | 48 |
| 0.37 smart | +0.100 | -0.009 … +0.205 | 34 | 5 | 2 | 0 |

Positive differences favor 0.38. Values in percentage points use a paired percentile bootstrap with 3,000 draws and seed 390215. Each draw resamples 100 original regions per family, keeping all three sizes together. These intervals describe the selected source mix. Shared documents and templates limit generalization. The error count is char-level, while better, worse and exact transitions count images.

正差表示 0.38 分数更高，单位为百分点。按五组分别重抽原始区域，每次把同一内容的三个尺寸放在一起。区间反映这批来源内部的不确定性，不能代表所有设备或文档。表中改善、退步和全对状态变化按图片计数。

| 0.38 vs. | Previously correct | Now wrong | Rate | New insertions | Fixed | Removed insertions |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR direct | 384532 | 693 | 0.180% | 11181 | 17795 | 31085 |
| Qwen3-VL-2B direct | 363814 | 439 | 0.121% | 20292 | 38259 | 54357 |
| GLM-OCR 2× + border | 402207 | 1127 | 0.280% | 101 | 554 | 10339 |
| 0.37 smart | 401491 | 179 | 0.045% | 59 | 322 | 318 |

For each comparator, we align both outputs independently to the same reference, preferring matching diagonals, substitutions, deletions and then insertions when backtracking. Now wrong counts previously correct reference positions that became substitutions or deletions. Insertions are counted separately by character and reference gap. Repeated letters and reordering admit several equally short alignments. These are output differences across pipelines, not a count of dictionary edits.

误改按两次对齐同一参考文本的结果计算。原来正确、现在替换或删除的字符位置计入误改，新增插入另列。重复文字或错序有多种对齐方式，不能把所有差异归为词库误改。0.38 共提示复核 1203 张，其中 876 张主指标全对。另有 290 张有错但未提示。

## Timing / 速度

| Mode / 模式 | 150 images / 秒 | Mean ms | Median ms | P95 ms | Calls / 1,500 images |
|---|---:|---:|---:|---:|---:|
| GLM-OCR direct | 30.64 | 204.3 | 166.3 | 407.6 | 1500 |
| Qwen3-VL-2B direct | 59.50 | 396.7 | 328.3 | 636.6 | 1500 |
| GLM-OCR 2× + border | 42.36 | 282.4 | 250.4 | 490.9 | 1500 |
| 0.37 smart | 48.15 | 321.0 | 262.2 | 673.9 | 2543 |
| 0.38 smart | 47.84 | 319.0 | 266.7 | 669.1 | 2629 |

Each timed run used 150 prespecified images, ten originals from each source at three sizes. All five policies ran separately once per image after warm-up, with rotating order. The clock includes routing, image preprocessing, reader calls and trace collection. Model startup, file decoding and writing predictions are excluded. The last column counts logical calls for the full set. The timing ratio of 0.38 to 0.37 was 0.994×.

每组随机抽 10 个区域，每个区域测三档，共 150 张。计时期间禁用结果复用。其余图片仅在同图内复用引擎、像素、尺寸和模式完全相同的读数。全组有 6440 次实际调用，另有 3232 次复用。运行失败 0 次。测量反映该机器上模型预热后的速度，不能直接推算其他电脑的性能。

## Table diagnostics / 表格诊断

0.38 returned full HTML tables on 90 of 300 table images. Keeping those tags gives 67.186%. A separate analysis removes recognized table markup only from complete table wrappers, yielding 99.722%. Visible digit sequences matched exactly on 252 of 300 images. Dropping tags cannot establish correct column associations. Digits alone also omit decimal points, exponents, signs and units.

0.38 的 300 张表格里有 90 张输出完整 HTML 表格。主分数保留这些标签。仅去掉完整表格包装中的标签后，字符错误由 20078 降至 170。这只是事后诊断，用户实际收到的输出没有被替换。数字串全对 252/300，也不能保证符号和单元格对应关系正确。

## Scope for a first stable release / 首个稳定版范围

On original-layout excerpts at 100% and 50%, 0.38 scored 99.945% and 99.916% on the older alphanumeric metric, or 99.732% and 99.692% with case and punctuation. At full size, 0 of 86517 previously correct reference characters became wrong relative to padded GLM, with 0 additional insertions. Of 900 original-layout images, 899 prompted review and 889 had only the single-region warning.

原版式正文在原尺寸和半尺寸下的历史英数指标分别为 99.945% 和 99.916%。对应严格指标为 99.732% 和 99.692%。该组 900 张里，共 899 张触发复核，其中 889 张只有单区域提示。复核提示是否能有效筛选错误仍需改进。双栏、复杂表格和精确数值转录应以试验功能单独说明。

[Storage exercise](storage39.py) used disposable SQLite databases created with 0.24, 0.37 and 0.38. Two labels survived the read and restore checks, one could be retracted without losing the other and the second project could not retract the first project's remaining label. These are small local checks. The proposed 99.9% original and 99% half-size alphanumeric thresholds were met on the original-layout group. A full-size relative harm target of at most 0.05% versus padded GLM and a time overhead limit of 25% versus 0.37 were also met. These are study targets only. Independent user onboarding, the public compatibility policy and broader migration coverage remain separate release decisions.

本机用三个旧版本各建一个临时数据库，检查读取、撤回、隔离、备份恢复和旧版本重新打开。每个库只有两条反馈。真实用户独立安装、跨环境迁移、兼容与弃用承诺仍需单独验收。
