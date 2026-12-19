# Windows OCR · 13 px at 50% / 半尺寸小字实测

**1.1.0a7 开发预览** · [English notes](#english-notes) · [逐图计数](windows-13px.csv) · [复算脚本](windows_13px.py)

两批新的 Segoe UI 灰度图均超过 95%。Windows GDI+ 十字体组仍低于目标。两种渲染方式对细笔画和字距的影响不同，请按自己的图片类型看结果。

## 同图配对

固定 Windows OCR，原字号 13 px，宽高各缩至 50%。两版输入逐图核对，同一张图及其答案的哈希一致。比较自适应页面读数，先于通用文字校对。按 NFC 规范化，忽略空白，保留大小写与标点。字符正确率为 100 × (1 − 总编辑距离 / 参考字符总数)。各组独立报告。

| 图片组 | 张数 | 参考字符 | 1.1.0a6 | 1.1.0a7 | 错误数 | 全文全对 |
|---|---:|---:|---:|---:|---:|---:|
| 原始回归组，句子重复 | 18 | 1,887 | 94.81% | 100.00% | 98 → 0 | 1 → 18 |
| 开发组 | 60 | 6,142 | 88.85% | 96.97% | 685 → 186 | 3 → 23 |
| 新图 A，Segoe UI | 120 | 12,727 | 88.27% | 96.05% | 1,493 → 503 | 2 → 27 |
| 新图 B，Segoe UI | 200 | 20,008 | 89.14% | 96.93% | 2,173 → 615 | 10 → 71 |
| 新图 C，GDI+ 十字体 | 200 | 20,700 | 91.57% | 91.87% | 1,744 → 1,682 | 44 → 44 |

原始组和开发组用于选择参数。A、B、C 的段落互不重复，测试前已固定模型与处理规则。A、B 使用同一字体、渲染器和文档来源。B 在 A 测完后从未用段落中顺序取出，中间未调参。A 有一张全大写、含下划线的标识符截图，两版均未读出文字，全部 138 个字符计入错误。C 的改善来自一张原本漏读的图片。Georgia、Cambria 和 Times New Roman 仍较难识别，分别为 85.05%、86.31% 和 87.75%。

| 新图组 | 改善 | 持平 | 退步 | 其中全对变错 | 新版正确率的 95% 区间 |
|---|---:|---:|---:|---:|---:|
| A | 110 | 8 | 2 | 0 | 93.51%–97.58% |
| B | 183 | 11 | 6 | 4 | 96.03%–97.66% |
| C | 1 | 199 | 0 | 0 | 89.54%–93.79% |

区间按图有放回抽样，每组使用 NumPy 随机种子 98407，重复 10,000 次，取 2.5% 和 97.5% 分位数。它只反映本组抽样波动。严格复核模式下，三组仍有错误的页面都标为需复核。提示针对整页，不能定位每个错误。开启通用校对后，A、B 的新版错误总数不变，C 为 1,677 个错误，正确率 91.90%。

## 滤镜与样本来源

- 新滤镜仅处理浅色背景、低对比度、深色笔画很少且灰阶丰富的小字。按图像特征选择，输入不包含字体名、文件名和参考文字。先重建灰度笔画，再放大至四倍，保留边界框到原图的映射。部分安装若缺少新权重，会尝试原有单色滤镜。另放宽了短尾行检测，避免两行粘连时漏掉字数很少的末行。
- 从已有单色滤镜出发，用 720 张随机字符图做 5,000 步本地 CPU 微调。图像包含十种字体和 12–15 px 的字号。训练目标为缩小之前的灰度像素。训练过程未使用用户文件或测试答案。运行时使用已有 NumPy、OpenCV 和 Windows OCR。无需下载其他引擎。
- 测试文字取自本机 Python 标准库英文说明段落。排除历史样本和重复段落后，675 段以种子 68131897 洗牌。依次取开发组 60 段、A 组 120 段、C 组 200 段和 B 组 200 段。A、B 使用 Pillow、Segoe UI、白底深灰字、18 px 行距。C 使用 Windows GDI+ ClearTypeGridFit，每种字体 20 张。均用 Lanczos 缩半。仓库只提供计数，不附测试原文、字体或截图。
- 原有 344 张回归图片的原始读数、页面预览和文字校对输出与原版逐图相同。网页 100%、75%、50% 的校对后正确率分别为 98.25%、96.50%、97.52%。先前独立组 50% 为 96.06%。

## 处理方式学习验证

用已知答案模拟确认。A 用原有 6 张校准，C 从旧压力组前 60 张中选取符合单块正文条件的 58 张。新图答案未参与选择。以下比较文字校对前的读数。

| 新图组 | Python 单引擎默认 | 始终预处理 | 单引擎按反馈选择 | 桌面默认 | 桌面按反馈选择 |
|---|---:|---:|---:|---:|---:|
| A | 10.67% | 96.05% | 96.05% | 96.05% | 96.05% |
| C | 6.92% | 91.87% | 82.63% | 91.87% | 91.87% |

桌面流程两组均保留默认方式，未测得学习的额外收益。单引擎在 C 组有 16 张保留默认，落后于始终预处理。对同类图片建议先在固定引擎下比较。不能从这次试验推断学习在任意场景都占优。

## English notes

With Windows OCR fixed, two previously unseen sets of half-size Segoe UI images reached 96.05% and 96.93% before spelling review. The 10-font GDI+ set reached 91.87%. The original 18 images contained repeated sentences and informed tuning. Four previously perfect images in the second new set regressed. Review flags cover a page, not every wrong character.

The filter restores pixels from faint grayscale text using weights trained on random glyphs. It does not consult reference text or fetch another reader. Confirmed processing choices did not change desktop accuracy on sets A and C. With a single Python reader on C, learned choices scored 82.63%, below always preparing the image at 91.87%.

Run `python benchmarks/windows_13px.py` to reproduce the paired point estimates from counts. The CSV contains per-image reference lengths, edit distances before and after spelling review, and the strict review flag. The original images and reference passages stay local.
