# Adaptive OCR Corrector 1.1.0b18 · PP-OCRv5 跨字体小字复核

> Historical experiment. The reference builders in this source snapshot now require a directory of pinned open fonts. They reconstruct the distributed tables, not the historical ones. See [asset notes](../THIRD-PARTY.md).

2026 年 12 月 22 日 · [English](#english) · [分组统计](beta18-summary.csv) · [逐图结果](beta18-scores.csv) · [新图读数](beta18-review.csv) · [耗时](beta18-latency.csv) · [核对脚本](paddle_b18_check.py) · [b17](beta17.md)

**普通设备卡 59/60，探头卡 53/60。** 每组需要至少 57 条全对才能达到 95%。换字体后，改进主要出现在已有笔画参考的字体上。未建表的六种字体中只有 Ebrima 多读对 1 条。

## 50% 独立新图

同一张图用同一份 PP-OCRv5 英文移动模型权重分别直读、按 b17 复核、按 b18 复核。完整记录要求从相应标签行提取编号、带符号数值和单位。标签不区分大小写，须有冒号。编号、正负号、小数点和单位大小写须完全匹配，数值与单位之间须有空白。站点、页眉和机架等文字另计全文编辑距离。

|新样本|原生直读|b17|b18|比 b17 修对 / 改错|
|---|---:|---:|---:|---:|
|普通设备卡|46/60 · 76.67%|58/60 · 96.67%|59/60 · 98.33%|1 / 0|
|普通探头卡|35/60 · 58.33%|52/60 · 86.67%|53/60 · 88.33%|1 / 0|
|扩展 A 设备卡|28/60|40/60|47/60 · 78.33%|7 / 0|
|扩展 A 探头卡|36/60|44/60|49/60 · 81.67%|5 / 0|
|扩展 B 设备卡|22/60|31/60|33/60 · 55.00%|2 / 0|
|扩展 B 探头卡|23/60|32/60|39/60 · 65.00%|7 / 0|
|未建表字体设备卡|16/60|24/60|24/60 · 40.00%|0 / 0|
|未建表字体探头卡|20/60|27/60|28/60 · 46.67%|1 / 0|

[按字体查看](beta18-fonts.csv)。每种字体包含 10 张设备卡和 10 张探头卡。四组各用六种字体，均在 Chrome 以 0.5 倍输出 14–17 CSS 像素的英文合成截图。已核对字体在本机可用。新图使用相同类型的模板，不能据此推断真实业务资料的准确率。

- 普通组使用 Arial、Verdana、Cambria、Consolas、Segoe UI 和 Tahoma。
- 扩展 A 使用 Georgia、Calibri、Times New Roman、Trebuchet MS、Courier New 和 Cambria Math。Times New Roman 由 11/20 提高到 16/20，Courier New 仅由 7/20 提高到 8/20。
- 扩展 B 使用 Candara、Constantia、Corbel、Lucida Console、Palatino Linotype 和 Gadugi。Palatino Linotype 由 7/20 提高到 11/20。
- 未建表组使用 Arial Narrow、Franklin Gothic Medium、Lucida Bright、Century、Ebrima 和 Baskerville Old Face。Baskerville Old Face 仅 3/20。参考表对这六种字体的帮助很小。

普通组 8 个错误中，优先复核筛选命中 6 个，需优先查看 52/120 张。仍需核对其他图片。探头卡的错误包括标签缺字、标签与编号粘连、W 与 UJ 混淆，以及 39.88 被读为 39,88。

## 易混编号

下表只统计编号和标签。样本为另取的 96 张挑战图。

|编号类型|直读|b17|b18|
|---|---:|---:|---:|
|重复字母|16/30|30/30|30/30|
|字母数字混合|18/30|28/30|29/30|
|单字母|21/24|23/24|23/24|
|其他字母组合|6/12|8/12|8/12|

另设相似前缀和反例两组，各 96 张。相似前缀组的 GI 从 1/6 增至 5/6，Gl 保持 5/6。NV、VU 和 0A 在两版中各为 6/6。反例组的 0A 由 1/6 增至 3/6，仍会被误读为 OA。每种前缀样本很少。

|整条记录|直读|b17|b18|
|---|---:|---:|---:|
|挑战设备卡|21/48|44/48|44/48|
|挑战探头卡|27/48|43/48|45/48|
|相似前缀设备卡|30/48|43/48|46/48|
|相似前缀探头卡|26/48|39/48|42/48|
|反例设备卡|25/48|41/48|45/48|
|反例探头卡|24/48|39/48|41/48|

## 改动和限制

b18 从多行文字的间距和笔画分布估计渲染样式，用原图检查少量候选，包括易混前缀、编号末位、标签、符号、小数点和单位。参考表保存单字符宽度和每列的三个统计量，不包含完整卡片、参考答案或字体文件。候选差距太小时保留原预览。改动仍需人工确认，原读数和已有警告保留。没有下载或切换其他 OCR。

首次试验使用 12 种参考字体，普通组为 58/60、56/60。有两张图片的原始编号或标签在复读时退步，随后加入原读数保护，参考表扩展到 18 种字体。首次试验的 648 张图归入调试组。最终七组 768 张新图单独计分。为防止将 3-4 kg 等范围误当小数，验收期间又收紧了格式判断，复跑相关样本。此前 720 张正确文本对照只用于检查校对层会不会主动改错，未计入 OCR 成绩。

## 复杂图耗时

普通组中参考文本至少四行的 60 张卡片，逐图交替运行两版，随后按正序和倒序各复测一次。先对每张图取三次耗时的中位数，再按升序取第 ⌈0.95 × 张数⌉ 项。复读耗时从初读返回计至生成预览。单位为毫秒。

|复杂图片|复读 P95，b17 → b18|含初读的总耗时 P95，b17 → b18|
|---|---:|---:|
|设备卡 30 张|725 → 713|1,399 → 1,496|
|探头卡 30 张|1,262 → 1,267|1,868 → 1,908|
|全部 60 张|993 → 846|1,620 → 1,496|

当两次整页识别的目标字段一致，且其他差异不涉及数值等风险信息时，程序可省去第三次整页识别。在这 60 张图上，额外整页调用从 7 次减至 6 次，局部行调用均为 123 次。合并 P95 是第 57 个用时，分组 P95 则分别是第 29 个，结果容易受个别慢图影响。两组含初读的 P95 都上升，尚无稳定提速的证据。并行回归也会影响计时。

## 仍需人工核对的字段

全部 3,451 张配对图中，b18 比 b17 多通过 139 张。未发现 b17 原本正确的整条、整表、整页或目标字段变错。上轮普通设备卡和探头卡均已参与调试，本次分别通过 59/60 和 57/60。抽取 20 张新图重复识别，三种读法的文本分别与首次一致。

最终新图中有六个字段原生直读正确，b17 和 b18 的预览都读错。这六张图的原生直读还存在其他错误，单看整条分数无法发现这些退步。在本地报告的逐图核对区选择“原生正确字段退步”，可以查看全部六张。

|图片 ID|原生直读正确的字段|两版预览的问题|
|---|---|---|
|28433a4cbc4200|LA-4194|字段名连成 Assetcode，无法提取|
|80fe50b044e5d2|CM-9637|变成 CM-9837|
|9b5ab1de57bfd3|QI-5463|变成 QT-5483|
|f2d75f9fd568b8|85.96|变成 86.96|
|4ea1ffba3925ba|BL-6629|字段名误读为 Iten code|
|42ad165e3b42a2|0A-7170|变成 OA-7170|

范围保护复跑覆盖 29 张可能受影响的图片。旧图 f9521864642c1d 的数值被读成 77-77，保护生效后也保留了初读标签 Levet。前后均未通过。另有调试图 4f26003851f799 的 Levd 变成 Lewd，全文编辑距离增加。

## 复算

本机使用 PaddleOCR 3.8.0、PaddlePaddle 3.3.1、PP-OCRv5_mobile_det 和 en_PP-OCRv5_mobile_rec。每个 CPU 实例使用两线程，关闭 MKL-DNN。预热后在同一实例交替运行，b17 加载对应交付快照中的复核模块。旧图的 b17 与直接识别使用存档结果，只比较正确率。

在仓库根目录执行以下命令。复算仅需 Python 标准库。生成图片另需 Chrome 和 Playwright，构建参考表另需 NumPy 与 OpenCV。输出目录和文件应为新路径。浏览器与系统字体版本可能影响像素。

```sh
python -I -B -X utf8 benchmarks/paddle_b18_check.py
node benchmarks/paddle_b18_cards.cjs cards-new holdout final
node benchmarks/paddle_b18_glyphs.cjs glyphs-new FONT_DIRECTORY
python -I -B -X utf8 benchmarks/build_font_checks.py glyphs-new new-checks.npz
```

[图片生成器](paddle_b18_cards.cjs) 的第二个参数还可选择 fonts、extended、unseen、challenge、stress 或 control。第三个参数 final 表示最终验收，trial 表示前期调试。单字符参考表由[渲染脚本](paddle_b18_glyphs.cjs)和[统计脚本](build_font_checks.py)生成。

## English

Using the same English PP-OCRv5 mobile reader, direct reading, b17 and b18 passed 46, 58 and 59 of 60 new asset cards. Probe cards passed 35, 52 and 53 of 60. Only the asset set reached 95%. All three fields must match, including case, signs and decimal separators.

Repeated-letter IDs stayed at 30/30. Mixed letter and digit IDs rose from 28/30 to 29/30. Gains were concentrated in the 18 fonts represented in the ink table. Six other fonts showed little benefit. These synthetic screenshots do not establish performance on real documents. Review critical values against the source image.
