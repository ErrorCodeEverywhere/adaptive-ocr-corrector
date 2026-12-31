# Adaptive OCR Corrector 1.1.0b14 · PP-OCRv5 半尺寸小字

2026 年 12 月 21 日 · [English](#english) · [分组统计](beta14-summary.csv) · [逐图结果](beta14-scores.csv) · [复杂图计时](beta14-latency.csv) · [生成图片](paddle_b14_cards.cjs) · [b13](beta13.md)

**两组新图都未达到 95%。** 设备卡仍有 8 条错误，探头卡有 6 条。探头卡比 b13 多读对 9 条，设备卡持平。全部 120 张都有复核提示，用户无法靠提示筛出这 14 条错误。

## 50% 新图

固定本机 PP-OCRv5 英文移动模型。同一张图分别做原图直读、b13 复核和 b14 复核。编号、带符号数值及单位必须能从对应标签行完整取出，大小写、负号和小数点都要正确。标签忽略大小写，需有冒号，数值和单位之间要有空白。三项全对才算整条正确。站点、机架和页眉等文字只计入全文字符指标。

|新图|直读|b13|b14|比 b13 修对 / 改错|距 57 条|
|---|---:|---:|---:|---:|---:|
|设备卡|45/60 · 75.00%|52/60 · 86.67%|52/60 · 86.67%|0 / 0|5|
|探头卡|37/60 · 61.67%|45/60 · 75.00%|54/60 · 90.00%|9 / 0|3|

|各字段正确条数，直读 → b13 → b14|编号及标签|带符号数值|单位|
|---|---:|---:|---:|
|设备卡|51 → 54 → 54|56 → 59 → 59|50 → 56 → 56|
|探头卡|40 → 48 → 56|54 → 57 → 58|53 → 56 → 58|

b14 局部复读可疑行。遇到字段名和编号粘连，至少两次读出相同的完整标签和编号，且原文末尾包含该编号时，才建议拆开。例如，样本 ad4575e5b0cc85 的 `ProBV-1260` 恢复为 `Probe ID: BV-1260`。仍有 `ProCT-2182` 未能拆开。另有 `YY` 被读作 `Y`、`SO` 被读作 `S0`、`+58.24` 被读作 `+5824`。不同裁切可能同时读错，使用前请对照原图。

## 复杂图的复读时间

事先将参考文本有四行及以上的卡片定义为复杂图。共 60 张，每类 30 张。复读时间从首次识别返回开始，到生成复核预览结束，包含额外识别、图像处理和预览整理。总耗时另从流程入口计时。P95 按耗时升序取第 ⌈0.95 × 张数⌉ 项。下表均为 b13 → b14。

|复杂图|复读 P95，毫秒|总耗时 P95，毫秒|额外整图调用|局部行调用|
|---|---:|---:|---:|---:|
|设备卡|895.38 → 1,013.42|1,637.02 → 1,762.58|4 → 3|39 → 40|
|探头卡|1,678.42 → 1,340.51|2,174.85 → 1,783.77|30 → 12|46 → 62|
|全部 60 张|1,431.89 → 1,241.73|1,956.62 → 1,762.58|34 → 15|85 → 102|

**复杂图复读 P95 降低 13.3%，其中设备卡反而增加 13.2%。** 两版设备卡的第 29 个耗时都来自 985126e9c2d7d9。这张图两次都回退到整图放大，流程保留放大后的读数，和单独直读不同。仅凭这一次计时无法判断波动原因。其余 119 张新图的原始输出与直读相同。

包括三行短卡时，设备卡 60 张的总耗时中位数为 602 → 608 毫秒，P95 为 1,306 → 1,202 毫秒。探头卡 60 张的中位数为 897 → 707 毫秒，P95 为 1,885 → 1,704 毫秒。

## 旧图回归

上轮的设备卡从 55/60 提高到 58/60，探头卡从 49/60 提高到 58/60。两组均为 96.67%，已参与调试。全部 1,171 张图中，b14 比 b13 多通过 43 张。没有从整条、整页或整表正确变成错误的样本，也没有已通过的目标字段变错。此结果仅限已测样本。

## 样本与验证范围

新图是同类模板的新实例。Chrome 以 0.5 倍输出 14–17 CSS 像素英文文本，覆盖六种字体及深浅背景。测试只说明这组小字截图的表现，真实业务图片、其他语言、其他引擎及 PaddleOCR-VL 尚需另测。

1. 第一轮设备卡和探头卡各读对 54/60。一张探头卡的 CQ 退成 CO，随后收紧了跳过整图复读的条件。
2. 第二轮分别读对 56/60 和 44/60。发现完全粘连的行被跳过后，增加了对完整行的交叉核对。这两轮已列为调试组。另有 48 张混合编号和单个 m 的反例，未把 m 改成 mm，编号仍会出错。
3. 最后冻结代码，另用 120 张独立新图验收。重跑其中 20 张，直读和两版预览文本分别逐张一致。两组新图各自报告成绩，之前各轮不参与本轮正确率计算。

本机已安装 PaddleOCR 3.8.0、PaddlePaddle 3.3.1，使用 PP-OCRv5_mobile_det 和 en_PP-OCRv5_mobile_rec。CPU 每个识别器两线程，关闭 MKL-DNN。预热后分两个进程交替调整运行顺序。对照在同一识别器实例加载 b13 提交 4ab929d 的行复核实现，并关闭 b14 新增的无冒号入口。未切换 OCR 或训练新权重。计时不含模型加载与人工确认，同时运行的回归测试可能影响绝对耗时。旧组直读和 b13 使用已存结果，只用于核对准确率。

在已安装 Playwright 和 Chrome 的环境运行 `node benchmarks/paddle_b14_cards.cjs out holdout`。把输出目录换成新的空路径，末项可选 `trial`、`second` 或 `guard`。四组重新生成的图片哈希均与原清单一致。字体及浏览器版本会影响像素，请按逐图 SHA-256 核对。

## English

The same local English PP-OCRv5 mobile reader processed each half-size screenshot. A record passes when the labelled ID, signed number and case-sensitive unit all match. On 60 new asset cards, direct reading, b13 and b14 passed 45, 52 and 52. On 60 new probe cards they passed 37, 45 and 54. Both sets fell short of 57/60. All 120 cards carried warnings, so these flags could not isolate the 14 errors.

For the 60 cards with at least four lines, the 95th percentile from the end of the first read to the completed preview fell from 1,432 to 1,242 ms. Probe cards improved, but asset cards rose from 895 to 1,013 ms. The comparison used warmed CPU readers with alternating order. Other tests ran concurrently. Earlier batches served as development data. These synthetic screenshots share templates and do not establish performance on new layouts or real documents.
