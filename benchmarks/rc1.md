# 1.0.0rc1 · Release checks / 候选版验证

[Release scope](../RELEASE.md) · [Aggregate counts](rc1.csv) · [Six-reader benchmark from 0.41](six41.md)

## English prose / 英文正文

**All 144 raw readings, page previews and review flags matched 0.41 exactly.** This candidate does not claim an OCR improvement. Full-size alphanumeric accuracy reached 99.820%, below the proposed 99.9% goal.

**144 张图的原始读数、页面预览和复核标记均与 0.41 一致。** 原尺寸英数正确率为 99.820%，低于内部建议目标 99.9%。

| Scale / 尺寸 | Direct | 2× + border | 0.41 | RC1 | RC1 A–Z, 0–9 | Exact / 全对 |
|---|---:|---:|---:|---:|---:|---:|
| 100% | 99.367% | 99.532% | 99.532% | 99.532% | 99.820% | 40/48 |
| 75% | 98.835% | 99.619% | 99.619% | 99.619% | 99.910% | 40/48 |
| 50% | 52.813% | 99.590% | 99.590% | 99.590% | 99.888% | 35/48 |
| All / 合计 | 83.671% | 99.580% | 99.580% | 99.580% | 99.873% | 115/144 |

The corpus has 16 new paragraphs from [An Introduction to R](https://cran.r-project.org/doc/manuals/r-release/R-intro.html) and 32 from [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html). They came from local snapshots of sources used in earlier studies. We excluded exact normalized matches to the earlier collections. Each region appears at 100%, 75% and 50%. We froze the image list and visible DOM text before inference. The live comparison preceded a compatibility fix that converts a NumPy scalar to the Python boolean required by layout analysis. The decision threshold is unchanged. Both versions used the same local GLM-OCR Q8 reader, signed Windows Vulkan runtime b13219 and identical model files. Every image ran through all four paths in rotating order without reusing model output.

Strict accuracy is one minus total NFC character edit distance divided by reference length, ignoring whitespace only. The 41,706 scored characters include the three sizes of 13,902 original positions. The alphanumeric column retains case-folded ASCII letters and digits after NFKC. Direct ran on the original pixels. The simple baseline used bicubic enlargement and 32-pixel white margins. Both versions ran smart page mode.

| Warm run / 预热后实测 | Seconds / 总秒数 | Character edits / 字符错误 |
|---|---:|---:|
| Direct | 22.47 | 6,810 |
| 2× + border | 27.51 | 175 |
| 0.41 | 27.05 | 175 |
| 1.0.0rc1 | 27.03 | 175 |

Startup and image decoding are excluded. A single timing pass cannot establish a speed difference between versions. RC1 and padded GLM returned identical text after removing whitespace. Relative to direct, RC1 improved 77 images, worsened four and tied on 63. Relative to 0.41, it introduced no new substitutions, deletions or insertions. In a fresh in-memory project, applying `Corrector.correct_text` to the smart readings with either the default `medium` or optional `low` threshold changed zero images. This test does not estimate behavior after learning.

The RC requested review on 98 images. Five images differed from the reference without a warning. A single full-size passage contained all 24 alphanumeric edits at that scale. GLM returned formula markup for the visible text `Var(y) = mu`. The image was flagged for review. We kept it in the denominator. This needs a separate decision before 1.0. Formula transcription remains experimental.

本组来自 R 手册 16 段、HTTP 规范 32 段，选用此前未测试的内容，来源家族与旧组有重合。每段测三档，共 41,706 个计分字符。参考答案取自网页可见文字，识别前已冻结。默认严格分数保留大小写和符号，仅去掉空白。GLM-OCR 放大加边后与两个版本的严格成绩相同。各跑一轮，不能据此认定版本间提速。

相比原图，RC 在 77 张改善、4 张退步、63 张持平。与 0.41 相比没有新增替换、删除或插入。用空白项目在 RC 页面输出上分别应用中、低两个文本建议门槛，均未改动文字。该结果不代表有学习历史时的表现。RC 共提示 98 张，另有 5 张存在字符差异却没有提示。高清组 24 个英数字符错误全部来自一个公式案例。模型把 `Var(y) = mu` 转成了公式标记，程序提示复核，统计保留该例。

## Storage / 数据库

The [upgrade exercise](upgrade_rc1.py) created disposable databases with 0.24, 0.37, 0.38, 0.39, 0.40 and 0.41. Each held four project or engine scopes, 48 records and 32 confirmations. RC1 read the database, retracted one label and added one new confirmation. The old version reopened that modified database. Both versions also opened a new file restored from the original snapshot. All six round trips passed. No private history was used.

六个历史版本各创建一份临时数据库，每份有四个独立范围、48 条记录和 32 个确认。RC 读取后撤回一个标签并新增一个确认，旧版可重新打开修改后的文件。双方都能打开从快照恢复出的新文件。六组均通过。此测试未接触用户私人数据库。

## Pending / 待验收

Independent first-use feedback, a decision on the formula case and confirmation of the public compatibility boundary remain open. These checks do not establish performance on new OCR engines, phone photographs, tables or multilingual pages.

独立用户首次安装与回退体验、公式问题的处置以及正式版兼容范围仍待确认。这组结果不覆盖手机拍摄、复杂表格和多语言页面。
