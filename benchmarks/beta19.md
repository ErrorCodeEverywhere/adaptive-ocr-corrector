# Adaptive OCR Corrector 1.1.0b19 · PP-OCRv5 初读字段保护

2026 年 12 月 22 日 · [English](#english) · [六个字段](beta19-guards.csv) · [新图读数](beta19-review.csv) · [分组](beta19-summary.csv) · [逐图](beta19-scores.csv) · [耗时](beta19-latency.csv) · [复算](paddle_b19_check.py)

**上轮被误改的 6 个字段全部恢复，其中 1 张整条通过。** 新设备卡通过 98/100，探头卡通过 94/100，探头卡距 95% 还差 1 条。两组的整条正确数与 b18 相同。

## 初读和复核冲突

|初读正确的内容|b18 预览|b19 预览|仍需核对|
|---|---|---|---|
|LA-4194|字段名粘连，未提取|LA-4194|数值行|
|CM-9637|CM-9837|CM-9637|数值行缺少分隔符|
|QI-5463|QT-5483|QI-5463|数值和单位|
|85.96|86.96|85.96|编号|
|BL-6629|字段名损坏，未提取|BL-6629|符号和单位|
|0A-7170|OA-7170|0A-7170|三个字段均通过|

固定 PP-OCRv5 读短记录时，程序保留未放大的初读及其行框。遇到冲突，先检查行位置、字段名、编号和后缀。单次放大不能覆盖完整编号。若原图笔画或独立裁切有充分证据，仍允许采纳复读结果。无法确认的项目保留提醒。不同裁切来自同一张图，可能同时读错。此保护不适用于所有版式和所有识别器。

## 半尺寸独立新图

同一张图、相同英文移动模型。带标签的编号、带符号数值和区分大小写的单位全对才记成功。标签忽略大小写，要求有冒号，数值和单位之间至少一个空白。小数点、逗号和负号按原文计分。辅助行不计入整条得分。

|测试组|直读|b18|b19|
|---|---:|---:|---:|
|普通设备卡|73/100|98/100|98/100|
|普通探头卡|63/100|94/100|94/100|
|换标签和布局的设备卡|29/60|57/60|57/60|
|换标签和布局的探头卡|43/60|53/60|53/60|
|扩展字体设备卡|29/60|47/60|47/60|
|扩展字体探头卡|32/60|51/60|51/60|
|未建表字体设备卡|19/60|26/60|26/60|
|未建表字体探头卡|24/60|34/60|34/60|
|易混编号设备卡|21/48|44/48|44/48|
|易混编号探头卡|21/48|43/48|43/48|
|合法反例设备卡|27/48|44/48|44/48|
|合法反例探头卡|31/48|43/48|43/48|

未建表字体的设备卡有两处原本正确的编号得到保护，但其他字段仍错。易混组单独看编号，重复字母 29/30、字母数字混合 28/30、单字母 24/24，均与 b18 相同。普通组仍有 8 条错误，优先复核筛选列出 91/200 张，命中其中 5 条。仍需逐条核对关键值。

## 回归和限制

上轮 60 张普通探头卡从 53 条提高到 58 条。这批已用于调试。另有 888 张首轮样本用于诊断误改，没有混入最终 752 张新图。最后 752 张使用新的生成种子，图像哈希均不与历史或调试图重复。它们仍是浏览器渲染的英文合成截图。验收期间发现编号首位和放大冲突的边界问题，随后修订保护规则，并重跑全部新图和可能受影响的旧图。最终结果属于可复查的工程验证，不宜当作从未看过错误的盲测。

5,091 张配对记录中，比 b18 新通过 14 张，未出现原本通过的整条、整页、整表或目标字段变错。与原生直读比较，在这些记录中未发现正确目标字段被改错。另有一张调试图 1a80837cccd663 的值原本就错，b18 为 +80.65，b19 保留 +80.85，参考值 +60.65，全文多一个字符错误。未对真实业务图像或所有语言作保证。

## 耗时

在普通组至少四行的 100 张图上，复读从初次识别返回计至生成预览。每组 50 张，按升序取第 48 个值。两轮均在同一 CPU 实例内按图交替运行 b18 与 b19。第二轮按反向图片顺序运行。两轮的系统并发负载差异较大，不把两轮绝对值直接相减。

|复杂图|首轮复读 P95，毫秒|反向复测 P95，毫秒|
|---|---:|---:|
|设备卡|1,884 → 2,137|413 → 435|
|探头卡|1,204 → 1,426|591 → 590|

没有稳定提速证据。首轮普通设备卡的总耗时中位数约 925 → 899 毫秒，探头卡约 907 → 909 毫秒。额外核对会消耗时间，尤其在争议集中时。原图默认先读，确认前保留全部证据。

## 复现

PaddleOCR 3.8.0、PaddlePaddle 3.3.1、PP-OCRv5_mobile_det 和 en_PP-OCRv5_mobile_rec，CPU 两线程，关闭 MKL-DNN。加载同一份本地权重，b18 使用上版归档内的复核逻辑。普通文本校对和项目学习关闭。复算无需下载模型。

```sh
python -I -B -X utf8 benchmarks/paddle_b19_check.py
node benchmarks/paddle_b19_cards.cjs sample-new holdout confirm
```

渲染需本地 Chrome 和 Playwright。另选 fonts、unseen、transfer、challenge 或 control，使用新输出目录。最后一项 confirm 对应上述新图，final 对应首轮调试。字体和浏览器版本可能影响像素。

## English

All six previously lost fields were recovered, but only one of the six records passed all checks. On the new half-size screenshots, the same PP-OCRv5 reader passed 73/100 asset cards directly and 98/100 with either b18 or b19. Probe cards passed 63/100 directly and 94/100 with either version. The priority filter caught five of eight errors across both groups. Critical values still require review.

All final samples were rerun after resolving conflicts found during acceptance. This is an engineering validation on synthetic data, not a claim of production accuracy or independent blind validation. There was no consistent speedup.
