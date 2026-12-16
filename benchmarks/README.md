# Comparing OCR engines · OCR 引擎对照

[RC4 cross-word evaluation / 跨词学习](learning-rc4.md) · [Counts](learning-rc4.csv)

[RC3 project feedback evaluation / 图形化学习对照](learning-rc3.md) · [Counts](learning-rc3.csv). The six-engine chart remains the underlying 0.41 baseline.

1.0.0rc2 changes distribution and installation. The recognition rules and the 0.41 benchmark remain unchanged. RC2 更新安装与分发，沿用 0.41 六引擎成绩。

[English README](../README.md#ocr-comparison) · [中文主页](../README.zh-CN.md#ocr-效果对比) · [All configurations / 完整数据](results.md) · [Per-image counts / 逐图计数](english.json)

## 0.27 · Precision / 严格模式

Read the [study design](precision27.md) before updating [distances](precision27.json). Keep the direct and resized baselines separate. Verify both READMEs with `python benchmarks/render.py --check`. 同时核对改对、误改和待核候选数。旧版对照使用同一批识别文本。

## 1.0.0rc1 · Prose regression / 正文回归

[RC results](rc1.md) · [Counts](rc1.csv). The six-engine chart still shows the 0.41 run. The RC adds release checks with no change to recognition. 候选版只增加发布验证，首页六引擎成绩保留原版本号。

## 0.41 · Six-reader comparison / 六引擎实测

[Matched run](six41.md) · [Aggregate counts](six41.json). Refresh the first chart on feature releases with matched inputs for all six readers at 100%, 75% and 50%. Compare direct, bicubic 2× without padding, prior smart and current smart. Keep focused studies underneath. If a reader was unavailable, mark it as unavailable or historical. Never silently substitute a different reader or an older run.

每次功能更新先列六引擎同图对比，再列本版专项结果。保留三个尺寸、四种处理方式、运行时间和误改统计。旧成绩与未实测项要明确标注。

## 0.41 · Small text and quotes / 小字与引号

[Protocol and limits](prose41.md) · [Paired counts](prose41.json). Compare Windows OCR and Tesseract.js live on the same 144 inputs. Keep the earlier GLM and Qwen call replays separate. 旧组回放只衡量版面处理和复核，不能推算模型速度。

## 0.40 · Table text and review / 表格文字和复核

[Live readings and replay](clean40.md) · [Counts](clean40.json). Keep the 162 fresh images separate from the 1,500 development images. Count both unnecessary flags and unflagged errors. 新图实测与旧图回放分别计分，保留无效复核与漏报数据。

## 0.39 · Independent evaluation / 独立验证

[Protocol and results](validation39.md) · [Aggregate scores](validation39.json) · [Reproduction](study39/README.md). The comparison measures 0.37 and 0.38. Release 0.39 changes the evaluation, with no new reader. Preserve the original scores, including literal HTML output. 表格标签产生的额外字符保留在主分数中，纯文本诊断单列。

## 0.38 · Reading order and symbols / 阅读顺序与符号

[Methods and limits](order38.md) · [Paired scores](order38.json). This comparison counts punctuation and case. Keep the old alphanumeric metric separate. Report the initial run and the later formatting replay separately. 本次主指标计入标点和大小写，英数另列。保留首轮结果和调整后的回放结果。

## 0.37 · Selective page splitting / 按需页面分区

[Protocol and limitations](select37.md) · [Paired results](select37.json). Report development and additional pages separately. Preserve both alphanumeric and symbol-sensitive scores alongside timing. 旧组与新组分开计分，同时保留退步和符号差异。

## 0.36 · Mixed pages / 混合页面

[Protocol and limits](mixed36.md) · [Aggregate counts](mixed36.json). Compare the same page pixels and reader set. Report paired losses and separate real documents from authored layouts. 同图对照，保留退步和数值间距问题，分开报告真实文档和自制页面。

## 0.35 · Adaptive routing / 自动选引擎

[Procedure and limitations](auto35.md) · [Aggregate data](auto35.json). Keep the class label and filename outside the decision function. Report warm timing separately from replay scores. 逐图路由只传像素，按三种任务分别列分母和固定引擎对照。

## 0.34 · Six-engine comparison / 六款引擎补测

[Protocol and caveats](six34.md) · [Matched counts](six34.json). Rebuild the English subset from independent.json. For each reader, preserve all native, zoom, padded and reviewed observations, including empty and truncated outputs. 保留缺失和截断记录，按相同图片、相同尺寸逐项核对，数值组不计待确认候选。

## 0.33 · Separate studies / 分场景对比

[Cross-check study](cross33.md) · [Counts](cross33.json). The first chart combines historical results with the original scoring method for each task. Regenerate both READMEs with the render script after a study changes. 保留各组版本、样本范围和计分单位，不把复核提示计为自动修复。

## 0.32 · Numeric fields / 数值字段

[Scoring and limits](values32.md) · [Exact matches](values32.json). Keep real cells, generated cases and additional formatting checks separate. Never count pending alternatives as accepted fixes. 字段完全匹配率与英数逐字符正确率不可直接对比。

## 0.31 · Selective retries / 按需重读

[Timing and accuracy](schedule31.md) · [Aggregate data](schedule31.json). Keep the 357-image evaluation separate from the 61-image timing batch. Report final text differences, additional calls and warm timings separately. 分开报告识别文字、额外调用次数和实测用时。

## 0.30 · Table retries / 表格重读

[Study design](cells30.md) · [Held-out results](cells30.json). Keep development, held-out and synthetic rows separate. Always report added calls, timing and damaged readings alongside gains. 保留原图和放大基线，单列退步、局部重读次数与计时。

## 0.29 · Feedback across pages / 跨页面验证

[Study design](field29.md) · [Aggregate distances](field29.json). Separate the benefits of resizing, automatic cleanup and human verification. 分开报告放大、通用清理和反馈的收益，不把待核建议计入自动正确率。

## 0.28 · Review budgets / 复核预算

[Ranking study](queue28.md) · [Measured counts](queue28.json). Refresh the ranked, random and input-order counts together. Use the separate one-size control to quantify the effect of repeated images. 将复核收益与自动识别正确率分开报告，并保留每张图只选一档的对照。

## 0.23 · Review requests / 复核分级

[Decision counts, strict scoring and timing / 分级统计、严格口径与速度](review.md)

## 0.26 · English name transfer / 英文名称迁移

For each engine, record native and padded OCR distances and all four project variants in [transfer26.json](transfer26.json). Check per-size denominators and totals with `python benchmarks/render.py --check`. Keep the 24 extra simulated confirmations separate from the equal-budget results. [Study design](transfer26.md).

请逐档核对字符数和各模式的编辑距离。额外提供保留反馈的结果需要单列。未复测的引擎保留历史版本和数据集标签。

## 0.25 · Feedback replay / 反馈回放

[Study design, controls and limitations / 计划、分组与限制](learning.md)

The headline reads learning.json. The earlier independent comparison retains its own cohort and scores. Run python benchmarks/render.py and python benchmarks/render.py --check to regenerate and verify all chart sets.

首图使用学习实验的汇总计数。前一版独立验证沿用原有样本和计分，两个实验不可直接比较版本增益。

## Independent evaluation · 新来源评测

[0.24 methods and limits · 试验设计与局限](independent.md)

Run python benchmarks/render.py to rebuild the chart from independent.json and python benchmarks/render.py --check to validate it. Only counts and image hashes are included. The remaining sections describe the earlier test sets.

运行上述命令可复建并核对对比图。公开数据只含计数和图片哈希。下方保留旧测试集及其方法。

## 0.22–0.23 · Archived chart / 旧版对比图

The 0.22 chart shows the same 500 English paragraphs at each size. GLM-OCR uses Accurate checks with three other readers available. PaddleOCR-VL includes the new formatting preview. Qwen and the three traditional engines retain their previous measurements. The four cards show overall character accuracy and its change in percentage points from PP-OCRv5 in 0.20. See [routing results](routing.md) for the change from 0.21.

首页图每档均为同一批 500 段英文。GLM-OCR 使用准确模式，另有三个可用的复核引擎。PaddleOCR-VL 包含新版排版清理。Qwen 与三种传统引擎沿用先前结果。顶部展示综合正确率及其相对 0.20 的 PP-OCRv5 的百分点变化。[查看相对 0.21 的变化](routing.md)。

The same engine keeps its label color across sizes, languages and layouts. Bar colors identify processing stages. Edit chart-colors.json and run python benchmarks/render.py to refresh both layouts.

同一引擎在不同字高、语言和屏幕尺寸中使用相同的名称颜色。长条颜色区分处理阶段。调整名称配色后，运行上述生成命令即可同步更新所有图表。

## Routing comparison · 路由对比

The headline uses routing-500.json and validates frame hashes against vision-500.json. 首页路由图与 0.21 逐张校验哈希。

[0.22.0a1 results and limitations · 复核效果和适用范围](routing.md)

Run python benchmarks/render.py to build the current comparison from routing-500.json and the same frame hashes in vision-500.json. Verify it with python benchmarks/render.py --check. Earlier comparisons retain their original configurations.

## Previous comparison · 早期版本对比

[0.21.0a1 methodology and limits · 0.21.0a1 方法和限制](vision.md)

The 0.21 chart reads vision-500.json and checks every frame hash against three-scales.json before rendering. Run python benchmarks/render.py to regenerate the charts, then python benchmarks/render.py --check to check the files. Earlier studies retain their own versions and datasets.

新版图表使用 vision-500.json，并与 three-scales.json 逐张校验截图哈希。更新后用上述两条命令重新生成并校验。下文保留历史测试的版本和样本范围。

## Archived pilot · 早期实验

[Six local engines and a separate Gemini subset · 六种本地引擎与 Gemini 小样本](model-study.md)

The earlier pilot uses aggregate counts from `model-study.json`. Keep the 50-passage and 4-passage groups separate. The release test below uses `english.json` and stays linked to the package version. Run `python benchmarks/render.py` to regenerate both sets of charts.

早期实验图使用 `model-study.json` 汇总数据，50 段与 4 段需分开计分。下面的公开版回归图使用 `english.json`，与软件版本对应。上述生成命令会更新两组图表。

## 0.20.0a1 · Paired English screenshots / 三档英文截图

The earlier 0.20 chart uses [per-image counts](three-scales.json) for 250 Python 3.13 documentation passages from 48 pages and 250 passages from 27 Project Gutenberg books. Each paragraph was tightly cropped from cached HTML at Chrome device scale factors 1, 0.75 and 0.50. Median ink heights by source were approximately 14–16, 12 and 6–8 px. Reference text came from the DOM. We sum per-crop Levenshtein distances after NFKC, case folding and filtering to ASCII letters and digits. Accuracy is one minus total distance divided by 139,858 reference characters per scale. A long omission counts for its full length. These are repeated measurements on the same paragraphs.

The first column reuses the frozen original predictions. The new adapters used Windows Media OCR en-US and Tesseract.js 6.0.1 with English LSTM in single-block mode at 150 DPI. Paddle used PP-OCRv5 mobile detection and English recognition. No agent decisions or learned feedback were measured. A tight crop can cause a detector to miss entire lines. On the 250 original-size book crops, a separate run with a fixed white border reduced native Paddle edits from 22,629 to 12. Do not extrapolate the raw baseline to full pages.

The first shared policy hurt Tesseract.js at 75% and Windows with retries at 50%. The revised policy was evaluated on the same set. For Windows with retries the first pass may differ from the single-engine run. The right column includes the whole policy change. Future validation must hold out these sources.

0.20 对比图使用同样的 500 段英文正文。其中 250 段来自 48 个 Python 文档页面，另 250 段来自 27 本英文书籍。按固定段落位置渲染三档截图，参考答案来自网页文字。原生列沿用同图存档。按段计算编辑距离后汇总，忽略大小写、标点与空白。这里没有测智能体独立判断或学习效果。原尺寸书籍单独加白边后，原生 Paddle 编辑数从 22,629 降到 12。裁切方式影响很大。Windows 加重读的流程可能同时改变首次识别。该批数据用于调整选图策略，今后盲测需要排除这些来源。

For future releases update `three-scales.json` with measured paired counts, then run `python benchmarks/render.py` and `python benchmarks/render.py --check`. The section below documents the archived 20-passage experiment. Keep `english.json` and its results under the original version until that experiment is independently rerun.

后续发版请用实测数据更新 `three-scales.json` 并运行上面两条命令。下文仅记录早期 20 段实验，未重跑时保留 `english.json` 的历史版本号。

## Archived fixed-input protocol · 早期固定输入流程

The figure uses the same 20 English passages at three Chrome device scale factors. At 1.00, 0.75 and 0.50 the median height of visible ink per line was about 16, 12 and 8 pixels. We measured consecutive rows with at least two dark pixels (grayscale below 177) and took the median per image and then across images. These are crop dimensions and text heights, not monitor resolutions or PDF DPI. The 50% group is a small-text stress test. A full bar means 100% character accuracy. Both versions include the Skill and local Paddle line retries. Neither uses the optional language model or prior enlargement. The small excerpts are rendered from the same [Python documentation](https://docs.python.org/3.13/tutorial/classes.html), © Python Software Foundation, under the [PSF license](https://docs.python.org/3.13/license.html).

三档采用同一批 20 段英文，Chrome 设备渲染比例分别为 100%、75% 和 50%。每行至少两个像素的灰度低于 177 时算作有笔画的像素行，对连续行的高度先取图内中位数，再对各图取中位数，分别约 16、12、8 像素。这些数值是段落截图的文字高度，不能换算成显示器分辨率或 PDF DPI。50% 是小字压力测试。满格表示正确率 100%。新旧两版均有 Skill 和 Paddle 局部重读，未预先放大或启用可选英文模型。

The 0.19.0a1 and 0.19.1a1 columns verify compatibility on fixed OCR inputs. The new PNG router runs **before** first-pass OCR and is deliberately excluded from this table. Its separate pilot is described in [image input](../skills/ocr-context-corrector/references/image.md).

0.19.0a1 和 0.19.1a1 固定输入对照只检查首次识别之后的处理。新入口在首次识别前选取图片尺寸，单独见[图片试跑](../skills/ocr-context-corrector/references/image.md)。

## What the columns measure

The three engines read identical PNGs. Each engine's first-pass text and boxes were frozen before review. The Skill and library share the same Python pipeline. We measured the code with an empty feedback history and no agent or human edits. A Skill installation by itself does not install a line recognizer or an English language model.

1. **Raw OCR** uses Windows Media OCR (en-US), Tesseract.js 6.0.1 (English LSTM, single block, 150 DPI metadata setting), or PaddleOCR (PP-OCRv5 mobile detector and English mobile recognizer on CPU). Windows boxes are unions of word bounds within each line. Its confidence is unavailable and stays unset. Blank lines are ignored consistently. Blank images still count as missing text.
2. **Skill only** runs automatic page layout, English or code review, and no extra OCR calls. It uses the original boxes and image geometry. This is the comparison to use if no recognition model is available for retries.
3. **Paddle retries** adds the same local Paddle English line recognizer to each first pass. Windows and Tesseract.js become hybrid pipelines. The number of calls depends on the gaps found in each reading. Enabling retries does not guarantee that a call will be made or accepted. See [page review](../skills/ocr-context-corrector/references/page.md).
4. **English model** enables the [optional masked model](../skills/ocr-context-corrector/references/english.md) on the same pre-correction text, up to eight positions per region. The detailed table includes variants with and without retries. The model does not run on blocks identified as code.

We scored 20 English passages and 12 Python snippets, rendered at 50% and 100% in Chrome, plus a 75% render of each prose passage. The same passage at several sizes is one source. Visible text from the Python 3.13 [tutorial](https://docs.python.org/3.13/tutorial/inputoutput.html) and [HOWTO pages](https://docs.python.org/3.13/howto/enum.html) supplied the reference. These technical pages share styles. They do not represent photos, arbitrary languages or all Windows installations.

The separate enlargement experiment takes the **50% PNGs** for prose, doubles both dimensions by bicubic interpolation and adds 32 white pixels on every side before any engine sees the image. It never substitutes the 100% render. This follow-up used the same passages. Its improvement is attributable to the input treatment when the raw and reviewed scores tie.

### Scoring and interpretation

For each image, normalize with NFKC, case-fold and retain ASCII letters and digits in reading order. Sum character Levenshtein distances and divide by the group's total reference length. Character accuracy is 100% minus this error rate, floored at 0% if insertions push the edit count above the reference length. Calculate percentage-point changes before rounding. The stricter check removes whitespace only. Neither metric verifies indentation or program behavior.

Each winning preset minimizes total edits on the entire group. We never pick the best output separately for each image. On ties, the README highlights a configuration with fewer components. The full table shows all ties. The previous-version column uses the same line model and the same frozen inputs. The earliest catalog-only version cannot process open text on this benchmark.

**0.18.0a1 observations.** Windows OCR returned no text on two half-scale passages and four half-scale code images. On the small passages, it took 85 Paddle line calls to reach 384 edits. Skill-only review left its 6,645 edits unchanged. Tesseract.js triggered only four retries. On normal-size Paddle code, the punctuation-sensitive edit count rose from 21 to 22 despite a tie on the headline metric. Results for one engine or image size should not be generalized to another.

## How to refresh

1. Freeze the source images and independent references. Run all three engines on the same inputs. Keep original, resized, code and prose groups separate. Score the previous and current versions with the same retry model. Record empty images, improvements and regressions. Keep private text, screenshots, weights and databases outside the repository.
2. Update `english.json` with measured results. Its `fields` array defines the order in each `edits` and `strict` array. Each image stores a SHA-256 digest, reference length and one record per engine. `reads` counts current local retries, and `empty` indicates empty first-pass output. Change the corpus ID if the inputs change. Preserve the previous measurements in version control. Do not relabel old numbers as current results.
3. Run `python benchmarks/render.py` from the repository root, then `python benchmarks/render.py --check`. The existing test workflow checks both README sections, the eight SVG files, detailed tables, release version and paired group coverage. It does not download models or rerun OCR. The included counts reproduce the tables, not the initial recognition runs.
4. Review the interpretation and exceptions in both languages. Update any version-specific claims and list any settings that could not be tested.

## 中文说明

三种引擎使用相同的 PNG，参考答案取自 Python 3.13 官方教程和 HOWTO 页面的可见文字。20 段正文和 12 段代码各渲染两种尺寸，另补测正文 75% 尺寸，共 84 张图。另将 20 张半尺寸正文图双三次插值放大两倍，四周加 32 像素白边，单独评分。这个操作没有使用高清原图。

- **原生 OCR** 保留首次读图结果。Windows 使用 en-US，Tesseract.js 6.0.1 使用英文 LSTM 单块模式，PaddleOCR 使用 PP-OCRv5 移动版检测模型和英文行模型。Windows 没有提供置信度，不人为补分。整张未识别出文字也计入漏字。
- **仅加 Skill** 使用原框、图片几何信息和本地校对逻辑，不再调用 OCR。测试不使用人工确认记录，也不让智能体另外改字。
- **再加 Paddle 重读** 让三个流程都可以调用同一个本地 Paddle 英文行模型。前两行属于双引擎组合。实际调用次数由首次识别结果决定。
- **再加英文模型** 在正文校对时启用可选本地掩码模型，每个区域最多检查八个位置。完整表另列出不重读、只加模型的结果。

每图分别做 NFKC 归一化、忽略大小写，只保留 ASCII 字母和数字，按阅读顺序计算编辑距离。总编辑数除以总参考字符数得到字符错误率。字符正确率为 100% 减去字符错误率。若插入错误导致编辑数超过参考字符数，正确率按 0% 显示，详细表保留实际编辑数。先用未舍入的正确率计算百分点变化，再保留两位小数。严格口径仅去掉空白。最佳方案以固定流程对整组的总编辑数为准，并列时主页优先展示组件更少的方案。

**0.18.0a1 的限制。** Windows 在两张低清正文和四张低清代码图上没有输出。低清正文仅加 Skill 仍有 6,645 次编辑，调用 Paddle 重读 85 行后才降到 384 次。Tesseract.js 只触发 4 次重读。原尺寸 Paddle 代码的主指标持平，但保留标点和大小写后从 21 次增至 22 次。样本均为技术文档，不代表其他应用的日常表现。

**复跑早期对照时**要用固定输入重新测量，记录上一版和当前版，更新 `english.json` 后执行 `python benchmarks/render.py`，再用 `python benchmarks/render.py --check` 检查。脚本同步生成置顶图、手机用图、双语表格和明细，不会运行 OCR。图表必须保留在两份 README 的最上方。公开数据只含逐图统计和摘要，不包含原文、截图、模型或个人数据库。测评范围变动时要注明，历史结果保留原版本号。
