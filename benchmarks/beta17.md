# Adaptive OCR Corrector 1.1.0b17 · PP-OCRv5 半尺寸小字

> Historical experiment. The reference builders in this source snapshot now require a directory of pinned open fonts. They reconstruct the distributed tables, not the historical ones. See [asset notes](../THIRD-PARTY.md).

2026 年 12 月 22 日 · [English](#english) · [分组](beta17-summary.csv) · [逐图得分](beta17-scores.csv) · [新图读数](beta17-review.csv) · [复杂图耗时](beta17-latency.csv) · [复算](paddle_b17_check.py)

**普通新图的设备卡和探头卡分别达到 88.33% 和 91.67%。** 两组还差 4 条和 2 条才到 95%。改进最明显的是重复字母和字母数字混合编号。换用六种未参与制作参考表的字体后，整条正确数与 b16 持平。

## 整条正确率

同一个英文 PP-OCRv5 移动模型在相同图片上分别直读、使用 b16 复核和使用 b17 复核。每条记录要求能从对应标签行提取完整编号、带符号数值和单位。标签忽略大小写，须有冒号。编号、数字、小数点、单位大小写均须匹配，数字和单位之间须有空白。机架、站点等辅助文字只影响全文编辑距离。

|50% 新图|直接识别|b16|b17|比 b16 修对 / 改错|
|---|---:|---:|---:|---:|
|普通设备卡|37/60 · 61.67%|51/60 · 85.00%|53/60 · 88.33%|2 / 0|
|普通探头卡|39/60 · 65.00%|54/60 · 90.00%|55/60 · 91.67%|1 / 0|
|易混编号设备卡|17/48|23/48|43/48 · 89.58%|20 / 0|
|易混编号探头卡|26/48|32/48|41/48 · 85.42%|9 / 0|
|额外字体设备卡|32/60|37/60|37/60 · 61.67%|0 / 0|
|额外字体探头卡|32/60|39/60|39/60 · 65.00%|0 / 0|
|反例设备卡|25/48|30/48|38/48 · 79.17%|8 / 0|
|反例探头卡|31/48|38/48|43/48 · 89.58%|5 / 0|

上轮的设备卡和探头卡都从 54/60 提升到 58/60，已参与调试。全部 2,035 张图片中，b17 比 b16 多通过 127 张，未发现整条、整页、整表或原先正确的目标字段由对变错。抽取 20 张普通新图重复识别，三种读法的文本分别与首次一致。

## 哪些编号更容易读对

下表只计易混编号组的编号和标签。即使编号正确，数值或单位出错仍会让上表中的整条记录失败。

|前缀类型|直读|b16|b17|
|---|---:|---:|---:|
|重复字母|11/30|12/30|29/30 · 96.67%|
|字母数字混合|18/30|19/30|28/30 · 93.33%|
|单字母|20/24|23/24|24/24|
|其他双字母|4/12|4/12|6/12|

另外 96 张反例专门检查合法的数字与大小写。00、01、10、50 开头的 24 个编号和 pp、Pp 开头的 12 个编号全部识别正确。当前预览只会把笔画候选替换为大写字母开头的前缀，无法借此恢复开头丢失的数字。0A 只有 1/6 正确。普通图中的 NV 和 VU 仍可能粘成 W，Gl、GI 等大小写相似的组合也会读错。

## b17 的改动和限制

- 当固定的 PP-OCRv5 读到一条带编号和测量值的彩色短记录时，程序比较原图各列的墨量及上下分布。它只检查短前缀的相似写法和可疑单位。候选之间差距太小就不替换。改动只进入待核对的预览，保留识别器原读数。
- 程序随包带有约 5.1 MiB 的笔画统计表。它由单独生成的字母、数字组合和单位制成，不包含测试卡答案。没有下载其他 OCR 或训练 PP-OCRv5。已知字体和相似的渲染条件有利于匹配。其他字体、扫描件、粗体和真实业务图像的表现仍需验证。
- 批处理优先复核在普通组标出 58/120 张，覆盖 12 个错误中的 11 个。挑战组 96 张全部进入优先列表。筛选不会自动确认读数。

## 成本与复现

在普通组参考文本至少四行的 60 张图上，复读从初读返回计至生成预览。设备卡 P95 从 864 增至 899 毫秒，探头卡从 1,614 降至 1,588 毫秒。60 张图累计额外整页调用均为 13 次，局部行调用由 106 次增至 108 次。含首次识别的单张总耗时中位数两版约为 678 毫秒。并行回归和调度会影响这次配对计时，不能据此宣称稳定提速。

本机 PaddleOCR 3.8.0、PaddlePaddle 3.3.1，CPU 每个识别器两线程，关闭 MKL-DNN。使用 PP-OCRv5_mobile_det 和 en_PP-OCRv5_mobile_rec，预热后交替运行。b16 加载交付快照中的行复核代码，关闭 b17 新增的笔画核对。b16 与 b15 的 OCR 算法相同，旧图的历史结果仅作回归对照。

[图片生成器](paddle_b17_cards.cjs) 用 Chrome 以半尺寸渲染 14–17 CSS 像素的英文卡片。四批共 432 张，与 1,603 张历史图像均无 SHA-256 重复。它们是同类模板的独立实例。额外字体组指定 Georgia、Calibri、Times New Roman、Trebuchet MS、Courier New 和 Cambria Math。其余三组使用 Arial、Verdana、Cambria、Consolas、Segoe UI 和 Tahoma。反例组在算法锁定后追加。各组分别报告，不合并计算正确率。

在仓库根目录执行以下命令。图像生成需安装 Playwright 和 Chrome，重建统计表需安装 NumPy 和 OpenCV。不同浏览器或字体版本会改变像素。

```sh
python -I -B -X utf8 benchmarks/paddle_b17_check.py
node benchmarks/paddle_b17_cards.cjs sample-new holdout
node benchmarks/paddle_b17_cards.cjs sample-ids challenge
node benchmarks/paddle_b17_cards.cjs sample-fonts fonts
node benchmarks/paddle_b17_cards.cjs sample-controls control
node benchmarks/paddle_b17_profiles.cjs profile-input FONT_DIRECTORY
python -I -B -X utf8 benchmarks/build_panel_profiles.py profile-input rebuilt.npz
```

## English

With the same local PP-OCRv5 mobile reader, direct reading, b16 and b17 passed 37, 51 and 53 of 60 new asset cards. Probe cards passed 39, 54 and 55 of 60. Both sets remain below 95%. The record must include the correct ID, signed number and unit.

On the separate challenge set, repeated-letter IDs improved from 12/30 to 29/30 and mixed alphanumeric IDs from 19/30 to 28/30. The additional font sets showed no gain over b16. These tests used synthetic English screenshots. The optional visual comparison is specific to small colour text and may miss digit-leading IDs. Verify changes against the source image.
