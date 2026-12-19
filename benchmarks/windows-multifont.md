# Windows OCR · 13 px 十字体测试 / Ten-font test

[English notes](#english-notes) · [逐图计数](windows-multifont.csv) · [复算脚本](windows_multifont.py) · [1.1.0a7 历史基线](windows-13px.md)

**1.1.0a8 开发预览**。固定使用 Windows OCR，13 px 英文缩至 50%。两批新图的字符正确率分别达到 **95.58%** 和 **95.87%**。各组均含十种字体，部分字体仍低于 95%。这里的正确率衡量字符。若要求整张图完全正确，两批新图分别只有 54 和 61 张通过。

## 测试结果

同图对照 1.1.0a7 和 1.1.0a8。两版均使用单个 Windows OCR 引擎、自适应页面识别与严格复核，按通用文字校对前的页面读数评分。NFC 规范化后忽略空白，保留大小写和标点。每组字符正确率为 100 × (1 − 总编辑距离 / 参考字符总数)。

| 每组 200 张 | 参考字符 | 旧版 | 新版 | 错误数 | 全文正确 | 改善 / 退步 |
|---|---:|---:|---:|---:|---:|---:|
| 原多字体组 | 20,700 | 91.87% | 95.45% | 1,682 → 941 | 44 → 62 | 97 / 4 |
| 历史压力组 | 20,440 | 92.64% | 95.31% | 1,504 → 958 | 52 → 66 | 98 / 3 |
| 历史留出组，本轮用于开发 | 19,378 | 90.98% | 95.17% | 1,748 → 936 | 35 → 43 | 92 / 3 |
| 独立新图 A | 19,642 | 93.20% | 95.58% | 1,336 → 869 | 34 → 54 | 109 / 5 |
| 独立新图 B | 19,498 | 92.81% | 95.87% | 1,401 → 805 | 47 → 61 | 92 / 2 |

五组均没有从全文正确变成有错的图片。仍有错误的页面都触发了复核，提示不能定位每一处错误。通用文字校对后，A、B 分别为 95.59% 和 95.88%。

A、B 按图有放回抽样 10,000 次，使用 NumPy 默认生成器、种子 98407。新版正确率的 95% 百分位区间分别为 94.43%–96.53% 和 94.70%–96.78%。两版差值的配对区间分别为 +1.74 至 +3.17 和 +1.83 至 +4.72 个百分点。两组点估计均过线，仍无法保证其他样本也超过 95%。

### 分字体结果

每格对应 20 张，依次为旧版 → 新版，单位为百分比。

| 字体 | 原多字体组 | 新图 A | 新图 B |
|---|---:|---:|---:|
| Arial | 93.11 → 94.43 | 96.59 → 97.72 | 96.66 → 97.39 |
| Calibri | 92.07 → 95.93 | 95.69 → 96.86 | 95.00 → 96.63 |
| Cambria | 86.31 → 92.94 | 88.14 → 93.25 | 87.44 → 92.55 |
| Consolas | 90.47 → 95.14 | 91.41 → 94.92 | 89.45 → 94.92 |
| Georgia | 85.05 → 96.19 | 94.34 → 96.32 | 88.85 → 96.75 |
| Segoe UI | 94.03 → 95.44 | 95.72 → 97.13 | 93.87 → 96.99 |
| Tahoma | 95.45 → 96.72 | 91.50 → 92.52 | 96.80 → 97.57 |
| Times New Roman | 87.75 → 91.54 | 88.75 → 93.98 | 90.04 → 93.48 |
| Trebuchet MS | 95.25 → 96.93 | 93.03 → 95.82 | 96.36 → 98.18 |
| Verdana | 98.73 → 98.77 | 96.52 → 97.15 | 93.74 → 93.74 |

## 为什么会选错处理方式

历史样本中有 14 张把相邻小字行当作大字，另 2 张把三行正文当作单个紧凑数值。程序现在检查行间墨迹密度和独立笔画的高度，只有足够多的小型连通区域支持分行时，才调整高度分组。表格几何检测和明确指定的数值路径仍优先。

用旧版在压力组前 60 张中符合条件的 58 张模拟确认，分别建立单引擎和页面记录。新版读取这两份记录，测试期间数据库哈希没有变化。选择依据仅为确认记录与当前图片特征。

| 测试组 | 始终预处理后读一次 | 单引擎按反馈选择 | 桌面默认页面流程 | 桌面按反馈选择 |
|---|---:|---:|---:|---:|
| 原多字体组 | 92.96% | 92.96% | 95.45% | 95.45% |
| 新图 A | 93.20% | 93.20% | 95.58% | 95.58% |
| 新图 B | 92.81% | 92.81% | 95.87% | 95.87% |

原组单引擎的学习结果从 82.63% 提高到 92.96%。之前漏掉的 16 张现在都选用了预处理。三组共 600 张中，学习选择没有一张比始终预处理多出错误。B 组有一张保留默认，错误数相同。页面流程三组均保留默认。超过 95% 主要依靠页面复读，不能算作学习带来的额外增益。

## 代价、风险和复算

- 新图 A 单图耗时中位数从 30.44 毫秒增至 121.15 毫秒，B 从 31.23 增至 124.28 毫秒。计时覆盖本机页面 Pipeline，复用同一引擎，不计桌面启动和评分。不同机器的结果会变化。
- 单块小字在现有桌面或单色滤镜路径上，若墨迹高度为 4–7 像素、区域不超过 24,000 像素且放大后尺寸允许，程序可使用同一个 Windows OCR 额外读取四种视图。按位置对齐单词，在实际读到的候选中比较支持数和英文词典覆盖率。首读原文和坐标保留。只有一个视图读到的长词，须在原图对应位置有明显墨迹才可补入。遇到缺失权重或复读故障，保留首读。纯图像预处理和直接读图不触发这项复读。
- 保护规则限制改动数字和常见标识符，但 OCR 本身仍可能漏字或错序。请对照原图核查数字、专名、运算符和补出的单词。
- 额外滤镜用本地随机字符生成的 1,500 张配对样本训练 10,500 步。训练目标为相应位置的清晰灰度笔画。推理使用 NumPy 和 OpenCV，不下载或切换引擎。测试答案和用户文档未用于训练。
- 新图来自本机 Python 标准库英文说明段落，排除历史样本和重复段落后，按种子 729341852 洗牌，前 200 段为 A，之后 200 段为 B。十种字体轮换，GDI+ ClearTypeGridFit 渲染，Lanczos 将宽高各缩至一半。两版逐图验证输入和答案哈希。两组均在算法固定后评分。
- 原 48 张网页每档校对后，100%、75%、50% 分别为 98.25%、98.62%、97.52%。75% 档有一张从 5 错增至 7 错。历史 200 张混合字号半尺寸组由 96.06% 提高到 96.99%。两批 Segoe UI 灰度图保持 96.05% 和 96.93%。
- 运行 `python benchmarks/windows_multifont.py` 从公开计数复算各组与各字体点估计。表中不含测试图片、参考原文或识别全文。

## English notes

Windows OCR reached 95.45% on the previous 10-font set and 95.58% and 95.87% on two new sets of 200 images. The first table reports character accuracy before spelling review, with whitespace excluded. Only 54 and 61 of the new pages matched exactly. Seven new pages regressed. None lost a perfect reading. Each font has only 20 examples per set. Both page-level bootstrap intervals for accuracy extend below 95%.

On eligible small text, the same Windows reader can make four extra passes. The preview aligns word boxes and ranks observed candidates. Median time per page rose from roughly 31 to 123 ms. Check original text and symbols. The updated height estimate resolved 16 wrong processing choices in the previous set. Reusing earlier confirmations matched unconditional preparation in the single-reader comparison. Desktop results came from page review without a change of reader. Run `python benchmarks/windows_multifont.py` to recalculate results from the count-only CSV.
