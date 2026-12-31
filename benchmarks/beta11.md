# Adaptive OCR Corrector 1.1.0b11 · 固定 PaddleOCR 同图验证

2026-12-21，本地 Windows 候选版。[English](#english) · [分组结果](beta11-paddle-summary.csv) · [逐图记录](beta11-paddle-pages.csv) · [生成新样本](paddle_cards.cjs)

**两条固定引擎路径在新题 75% 和原尺寸各通过 30/30。50% 的 PP-OCRv5 为 24/30，VL 为 28/30。** 本批每档需要至少 29 张全对才能超过 95%。卡片全部要求人工核对，不能据此推断已达到无人值守录入标准。

## 用法与改动

桌面选择固定的 PP-OCRv5 或 PaddleOCR-VL。Python 可将同一个 reader 放入单引擎 OCRRouter，选择 adaptive 后调用 read_page(image, smart=True)。Skill 使用单引擎的 --page --smart 路径。直接识别、调用方已有的普通 Pipeline、明确指定的单值核验和多引擎路由保留各自的行为。已经学习的处理选择可能先于默认路径执行。本次使用空项目。

- 对符合条件的短标签记录先读原图，候选只来自当前引擎。轻量版对照无白边放大，小字按需要再看锐化或窄幅版本。VL 对较清晰的记录保留原图，小字使用对比度复读。涉及字符替换时，VL 还须通过原比例和原极性的放大读数确认。无法完成复读时保留原文。
- 复核路径保留原读数、原框与提示。只在可信条件下重排分隔符，数字、符号和单位发生冲突时不靠词表猜值。若发现疑似粘连的字段名，可建议拆分已知词并标记核对。原文与预览均需要用户确认。未进入专用复核的输入仍走旧路由，其 raw 可能已做图像准备。
- 对有独立文本框的 PP-OCRv5 数值表格，检查列边缘、行间距与顺序。空位不左移，重叠和歧义不强行分列。VL 缺少可靠框时不虚构列。

## 最后冻结的新题

独立生成 30 条设备记录，每条渲染三档，共 90 张，含 6 种字体、深浅背景、正负数和不同大小写单位。新题源数据在最终规则确定前生成，未用于选择变换。两组使用同一模板家族，不能视为跨领域独立实测。每张都要求编号、数值和单位三项完整正确。严格匹配带标签的行，空格或断行可能使字段不可提取。直读与 b10 并非同一种基线。

|固定入口|尺寸|原图直读|b10|b11|相对 b10 修对 / 改错|b11 字符正确率|
|---|---:|---:|---:|---:|---:|---:|
|PP-OCRv5|50%|24|23|24|3 / 2|99.35%|
|PP-OCRv5|75%|30|28|30|2 / 0|100%|
|PP-OCRv5|100%|29|27|30|3 / 0|100%|
|PaddleOCR-VL 1.8|50%|28|27|28|1 / 0|99.88%|
|PaddleOCR-VL 1.8|75%|30|28|30|2 / 0|100%|
|PaddleOCR-VL 1.8|100%|28|26|30|4 / 0|100%|

每行 30 张。50% 新题与直读持平，两种引擎均未把原本整条正确的记录改错。但 PP-OCRv5 没有保住 b10 偶然修对的两条，分别为 2d14af1d8f0198 和 e286fe151df587。前者的 -43.18 仍读作 -13.18，后者的 -60.18 仍读作 -50.18。均触发复核。核对负号、首位数字与单位时必须回到原图。VL 的两条遗漏分别涉及近似号与负号、4 与 1。

## 回归、边界与代价

|测试组|尺寸|直读|b10|b11|
|---|---|---:|---:|---:|
|PP-OCRv5 旧卡片 /30|50%、75%、100%|17、29、29|17、27、26|26、30、30|
|VL 旧卡片 /30|50%、75%、100%|25、30、30|23、30、29|29、30、30|
|PP-OCRv5 首批设备记录 /30|50%、75%、100%|25、26、28|20、25、27|25、28、28|
|VL 首批设备记录 /30|50%、75%、100%|30、30、30|26、30、28|30、30、30|
|PP-OCRv5 逐格正确 /20|75%、100%|0、0|0、0|19、19|
|VL 逐格正确 /20|75%、100%|0、0|0、0|0、0|
|PP-OCRv5 13 px 正文 /10|50%、75%、100%|1、10、10|2、10、10|2、10、10|
|VL 13 px 正文 /10|50%、75%、100%|10、10、10|10、10、10|10、10、10|

首批设备记录暴露 RO-4365 被两次变换一致误读成 RD-4365，已用于修正规则，归入回归集。首批另有 1 条 PP-OCRv5 的 75% 样本原读为 MHZ、b10 为正确的 MHz、b11 保留 MHZ 等待核对。两档表格只在每行与每列逐格一致时通过。文字全对但未分列也算失败，不能把 0 解释为没认到文字。空白图两条路径各三张均保持空白。新逻辑带来额外识别开销。新题 PP-OCRv5 50% 单张中位数从 b10 的 0.56 秒升至 1.76 秒，VL 从 0.11 秒升至 0.20 秒。各批并发、负载不同，时间只供参考。

共 343 张图，每张分别用两个固定引擎对照直读、b10 和 b11，共 686 行记录。旧卡片已参与调试。所有结果都按缩放和任务分开，未合并为综合百分比。b11 未发生原图直读全对、预览变错的整条或整页退步，但 PP-OCRv5 有 5 张普通正文的字符编辑错误比直读多。每组样本有限，不保证对其他语言、扫描件或显示器同样有效。

## English

Fixed PP-OCRv5 and PaddleOCR-VL 1.8 keep the original reading for eligible short labelled records and compare additional views with the same reader. Inspect conflicting values against the image. PP-OCRv5 can also restore tabs in unambiguous numeric grids. The ordinary direct reader and multi-engine selection are unchanged.

Each row in the first table represents 30 synthetic English records at one scale. The columns show direct OCR, b10, b11, fixes and regressions against b10, and character accuracy. All three fields must match. At 75% and 100%, both readers returned 30 complete records. At 50%, b11 matched direct OCR at 24/30 and 28/30. Two correct b10 quantities regressed in PP-OCRv5 at half size. The earlier panels and first validation batch were used in development. The final set shares template conventions and does not establish field performance. Check the linked per-image data for flags, timings and failures.
