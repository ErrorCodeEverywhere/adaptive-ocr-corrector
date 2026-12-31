# OCR Pipeline · 阶段评估 / Stage evaluation

[English guide](#english-guide) · [五步计划](adapters.md)

## 怎样评估自己的 OCR

1. 已有识别结果时，在“文字校对”中粘贴或导入文字并校对。图片可直接用原有引擎识别。
2. 展开“阶段评估”，点击“评估各阶段”。留空标准答案可查看耗时和改动量。要看正确率，粘贴一份独立核对过的原文，再评分。每份文字最多 12,000 个字符。
3. 查看“修复”和“新增错误”。例如，标准答案是 `abc`，识别从 `xbc` 变成 `abx`，前后都错一个字符，但修复和新增各为 1。每一行只和同一张表的上一行比较。

固定使用 Windows OCR、原生 Tesseract、Tesseract.js 或 PP-OCRv5 时，可以在选图前勾选“下次对照原图与预处理效果”。这会额外用同一引擎直读原图和预处理图片各一次，下一次自动取消。对照结果单列，正常的页面读数保持不变。如需保存错误统计，另见[处理方式学习](processing.md)。智能自动模式可能在不同区域使用不同引擎，因此不提供此对照。

**项目预览**与通用校对使用同一份输入。两者之差包含词库、已确认反馈和项目保护规则的影响。临时手改不计入自动预览。请在学习这条样本前评估，避免用同一条答案训练和验收。标准答案仅用于本机评分，不发给引擎，不写入项目记录。

## Windows OCR 回归实测

本机 1.1.0a5 测试了已有的 144 张网页截图和另外 200 张此前留出的渲染样本。后者已在以往版本评测中使用。每组按参考字符总数计算，未跨尺寸平均。

| 样本 | 参考字符数 | 原图直读 | 仅预处理后直读 | 完整页面流程含通用校对 | 全文正确 |
|---|---:|---:|---:|---:|---:|
| 网页 100% | 9,652 | 97.78% | 98.24% | 98.25% | 20/48 |
| 网页 75% | 9,652 | 92.26% | 96.67% | 96.50% | 9/48 |
| 网页 50% | 9,652 | 4.05% | 96.62% | 97.52% | 6/48 |
| 独立组 50% | 19,737 | 1.99% | 95.68% | 96.06% | 78/200 |

前两列识别结果来自同一 Windows OCR 的配对直读。完整页面流程从原图另行开始，包含自适应处理、版面分析和可能的重读。75% 网页组中，完整流程比单独预处理多错 17 个字符。高字符正确率仍可能伴随较低的全文全对率。

| 样本 | 预处理修复 / 新增 | 预处理后退步图片 | 页面原文错误 → 页面读数错误 → 通用校对后错误 |
|---|---:|---:|---:|
| 网页 100% | 96 / 52 | 3 | 179 → 169 → 169 |
| 网页 75% | 549 / 123 | 4 | 344 → 338 → 338 |
| 网页 50% | 8,997 / 62 | 0 | 355 → 239 → 239 |
| 独立组 50% | 18,550 / 59 | 0 | 782 → 782 → 778 |

配对直读以原图为基线。图片退步指该图的错误总数增加，同一张图中可能同时发生修复和误改。独立组的通用文字校对修复 4 处，新增 0 处。此次未加载个人词库，无法据此估算个性化学习的平均收益。

| 单图耗时中位数（毫秒） | 原图直读 | 单独预处理 | 处理后直读 | 整页识别（含内部处理） | 整页后的通用校对 |
|---|---:|---:|---:|---:|---:|
| 网页 100% | 11.26 | 5.27 | 24.86 | 32.99 | 0.33 |
| 网页 75% | 13.27 | 3.50 | 22.09 | 27.98 | 0.34 |
| 网页 50% | 5.84 | 30.12 | 31.92 | 54.03 | 0.33 |
| 独立组 50% | 2.15 | 15.47 | 16.87 | 32.71 | 0.20 |

各列独立计时，整页识别与配对直读属于不同实验。耗时不包括界面启动和评分，实际速度取决于设备与缓存。

## 评分方法

使用 Unicode NFC，忽略空白，保留大小写和标点。字符正确率为 `100 × (1 − 编辑距离 / 参考字符数)`，插入过多时结果可以为负。改动量是相邻文本的最短编辑距离。无标准答案时正确率、错误和修复等字段为 `null`。

每段文字独立与标准答案对齐，从末尾依次优先匹配、缺字、多字、替换。对照每个参考字符和字符间隙的错误数，减少计为修复，增加计为新增错误。同一位置从一种错误换成另一种仍算错误。重复字符可能有多种等价对齐，具体归因依赖这一规则。净修复量始终等于前后错误数之差。

## English guide

Open **Stage evaluation** after reading a PNG or reviewing text. Leave the reference blank for edit counts and timings. Paste independently verified text to measure errors, fixes, new errors and changes in percentage points. Each passage is limited to 12,000 characters. The reference stays on this computer and never enters OCR or learning. Temporary manual changes are excluded.

With a [supported fixed reader](processing.md#english-guide), opt in before choosing a PNG for two additional passes on the original and prepared image. The page workflow runs separately. The tables above show a regression run on three groups of 48 existing screenshots and 200 previously tested half-size images. The complete workflow scored 97.52% and 96.06% on the two half-size groups. Only 6/48 and 78/200 pages matched exactly after normalization. At 75%, preprocessing alone made 17 fewer errors than the page workflow.

~~~python
from adaptive_ocr import OCR, Pipeline, evaluate_stages

scores = evaluate_stages({"raw": "xbc", "preview": "abx"}, "abc")
assert scores.stages[-1].fixed == scores.stages[-1].introduced == 1

review = Pipeline().evaluate_result({"text": "The optional arqument is missing."},
                                    "The optional argument is missing.")
print(review.report.to_dict())  # Numeric report only

with OCR.windows() as engine:
    pair = Pipeline(engine, preprocessing="windows").evaluate(
        "page.png", "Independently checked text", compare_direct=True)
    print(pair.report.to_dict())
~~~

~~~console
adaptive-ocr-pipeline correct export.json --format json --reference answer.txt
adaptive-ocr-pipeline correct passage.txt --evaluate
adaptive-ocr-pipeline run page.png --engine windows --mode windows --compare-direct --reference answer.txt
~~~

The CLI reads UTF-8 references and includes the regular OCR output alongside the numeric report. Omit `--text` when evaluating. Python and CLI comparisons add **one** direct call to the same configured reader, including an explicitly selected local service. Use an original image and a single reader. A router can be evaluated without a direct comparison. For isolated preprocessing effects, select an explicit preparation mode and a deterministic reader. Native auto mode may include layout and retries.

Scores use NFC, ignore whitespace and preserve case and punctuation. Accuracy is 100 × (1 − Levenshtein distance / reference length) and may be negative. Fixes and new errors count decreases and increases at aligned reference positions or gaps. Ties prefer matches, deletions, insertions and substitutions in reverse traversal. Wrong-to-wrong changes in the same slot do not earn a fix.

With a project, the general and project previews use the same reading. Their difference includes dictionary and protection rules as well as feedback. Keep evaluation examples separate from training. The Python timings `general_only` and `direct_ocr` are extra comparisons. Native page timing includes internal processing. The Windows full review time already includes general review.
