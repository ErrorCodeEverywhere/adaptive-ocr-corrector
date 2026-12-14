# Comparing OCR engines · OCR 引擎对照

[English README](../README.md#ocr-comparison) · [中文主页](../README.zh-CN.md#ocr-效果对比) · [All configurations / 完整数据](results.md) · [Per-image counts / 逐图计数](english.json)

## Reading the chart · 如何读图

The first figure in each README uses the same half-scale passages and edit counts as the table. The three bars in each group show raw OCR, the previous release and the current release. A full bar represents 100% character accuracy. Higher is better. Both releases include the Skill and Paddle line retries. The headline highlights PaddleOCR, with the change from the previous version in percentage points. The table compares the current version with raw OCR instead. It excludes enlargement and the optional language model. Exact values and alternative setups are listed below the figure.

两份 README 的第一张图和表格使用同一组半尺寸英文正文数据。每组三根条形依次展示原生 OCR、上一版和当前版，均从 0% 起算，满格代表 100% 字符正确率。两版都使用 Skill 和 Paddle 局部重读。顶部显示 PaddleOCR 相对上一版的正确率变化，表格则以原生 OCR 为基准。变化均用百分点表示。未预先放大图片，也未使用可选英文模型。下方表格另列其他配置。

## What the columns measure

The three engines read identical PNGs. Each engine's first-pass text and boxes were frozen before review. The Skill and library share the same Python pipeline. We measured the code with an empty feedback history and no agent or human edits. A Skill installation by itself does not install a line recognizer or an English language model.

1. **Raw OCR** uses Windows Media OCR (en-US), Tesseract.js 6.0.1 (English LSTM, single block, 150 DPI metadata setting), or PaddleOCR (PP-OCRv5 mobile detector and English mobile recognizer on CPU). Windows boxes are unions of word bounds within each line. Its confidence is unavailable and stays unset. Blank lines are ignored consistently. Blank images still count as missing text.
2. **Skill only** runs automatic page layout, English or code review, and no extra OCR calls. It uses the original boxes and image geometry. This is the comparison to use if no recognition model is available for retries.
3. **Paddle retries** adds the same local Paddle English line recognizer to each first pass. Windows and Tesseract.js become hybrid pipelines. The number of calls depends on the gaps found in each reading. Enabling retries does not guarantee that a call will be made or accepted. See [page review](../skills/ocr-context-corrector/references/page.md).
4. **English model** enables the [optional masked model](../skills/ocr-context-corrector/references/english.md) on the same pre-correction text, up to eight positions per region. The detailed table includes variants with and without retries. The model does not run on blocks identified as code.

We scored 20 English passages and 12 Python snippets, each rendered at 50% and 100% in Chrome. The same passage at two sizes is one source. Visible text from the Python 3.13 [tutorial](https://docs.python.org/3.13/tutorial/inputoutput.html) and [HOWTO pages](https://docs.python.org/3.13/howto/enum.html) supplied the reference. These technical pages share styles. They do not represent photos, arbitrary languages or all Windows installations.

The separate enlargement experiment takes the **50% PNGs** for prose, doubles both dimensions by bicubic interpolation and adds 32 white pixels on every side before any engine sees the image. It never substitutes the 100% render. This follow-up used the same passages. Its improvement is attributable to the input treatment when the raw and reviewed scores tie.

### Scoring and interpretation

For each image, normalize with NFKC, case-fold and retain ASCII letters and digits in reading order. Sum character Levenshtein distances and divide by the group's total reference length. Character accuracy is 100% minus this error rate, floored at 0% if insertions push the edit count above the reference length. Calculate percentage-point changes before rounding. The stricter check removes whitespace only. Neither metric verifies indentation or program behavior.

Each winning preset minimizes total edits on the entire group. We never pick the best output separately for each image. On ties, the README highlights a configuration with fewer components. The full table shows all ties. The previous-version column uses the same line model and the same frozen inputs. The earliest catalog-only version cannot process open text on this benchmark.

**0.18.0a1 observations.** Windows OCR returned no text on two half-scale passages and four half-scale code images. On the small passages, it took 85 Paddle line calls to reach 384 edits. Skill-only review left its 6,645 edits unchanged. Tesseract.js triggered only four retries. On normal-size Paddle code, the punctuation-sensitive edit count rose from 21 to 22 despite a tie on the headline metric. Results for one engine or image size should not be generalized to another.

## How to refresh

1. Freeze the source images and independent references. Run all three engines on the same inputs. Keep original, resized, code and prose groups separate. Score the previous and current versions with the same retry model. Record empty images, improvements and regressions. Keep private text, screenshots, weights and databases outside the repository.
2. Update `english.json` with measured results. Its `fields` array defines the order in each `edits` and `strict` array. Each image stores a SHA-256 digest, reference length and one record per engine. `reads` counts current local retries, and `empty` indicates empty first-pass output. Change the corpus ID if the inputs change. Preserve the previous measurements in version control. Do not relabel old numbers as current results.
3. Run `python benchmarks/render.py` from the repository root, then `python benchmarks/render.py --check`. The existing test workflow checks both README sections, the four SVG files, detailed tables, release version and paired group coverage. It does not download models or rerun OCR. The included counts reproduce the tables, not the initial recognition runs.
4. Review the interpretation and exceptions in both languages. Update any version-specific claims and list any settings that could not be tested.

## 中文说明

三种引擎使用相同的 PNG，参考答案取自 Python 3.13 官方教程和 HOWTO 页面的可见文字。20 段正文和 12 段代码各渲染两种尺寸，共 64 张图。另将 20 张半尺寸正文图双三次插值放大两倍，四周加 32 像素白边，单独评分。这个操作没有使用高清原图。

- **原生 OCR** 保留首次读图结果。Windows 使用 en-US，Tesseract.js 6.0.1 使用英文 LSTM 单块模式，PaddleOCR 使用 PP-OCRv5 移动版检测模型和英文行模型。Windows 没有提供置信度，不人为补分。整张未识别出文字也计入漏字。
- **仅加 Skill** 使用原框、图片几何信息和本地校对逻辑，不再调用 OCR。测试不使用人工确认记录，也不让智能体另外改字。
- **再加 Paddle 重读** 让三个流程都可以调用同一个本地 Paddle 英文行模型。前两行属于双引擎组合。实际调用次数由首次识别结果决定。
- **再加英文模型** 在正文校对时启用可选本地掩码模型，每个区域最多检查八个位置。完整表另列出不重读、只加模型的结果。

每图分别做 NFKC 归一化、忽略大小写，只保留 ASCII 字母和数字，按阅读顺序计算编辑距离。总编辑数除以总参考字符数得到字符错误率。字符正确率为 100% 减去字符错误率。若插入错误导致编辑数超过参考字符数，正确率按 0% 显示，详细表保留实际编辑数。先用未舍入的正确率计算百分点变化，再保留两位小数。严格口径仅去掉空白。最佳方案以固定流程对整组的总编辑数为准，并列时主页优先展示组件更少的方案。

**0.18.0a1 的限制。** Windows 在两张低清正文和四张低清代码图上没有输出。低清正文仅加 Skill 仍有 6,645 次编辑，调用 Paddle 重读 85 行后才降到 384 次。Tesseract.js 只触发 4 次重读。原尺寸 Paddle 代码的主指标持平，但保留标点和大小写后从 21 次增至 22 次。样本均为技术文档，不代表其他应用的日常表现。

**每次更新**都要用固定输入重新测量，记录上一版和当前版，更新 `english.json` 后执行 `python benchmarks/render.py`，再用 `python benchmarks/render.py --check` 检查。脚本同步生成置顶图、手机用图、双语表格和明细，不会运行 OCR。图表必须保留在两份 README 的最上方。公开数据只含逐图统计和摘要，不包含原文、截图、模型或个人数据库。测评范围变动时要注明，历史结果保留原版本号。
