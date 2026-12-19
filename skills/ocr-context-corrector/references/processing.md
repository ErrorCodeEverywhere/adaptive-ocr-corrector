# 按确认反馈选择处理方式 / Learning processing choices

[五步计划](adapters.md) · [阶段评估](evaluation.md) · [English guide](#english-guide)

## 在 Windows 上使用

1. 在设置中固定使用已有的 Windows OCR、Tesseract.js、原生 Tesseract、PP-OCRv5 或[已验证的 RapidOCR、EasyOCR、Umi-OCR](existing.md)。选择要学习的项目。智能自动和视觉模型保留原有流程。
2. 选图前勾选“下次对照原图与预处理效果”。程序会运行默认页面流程，再用同一引擎额外识别原图和预处理图各一次。下次读图时此选项自动取消。Windows OCR 使用小字预处理，其他受支持的引擎使用两倍放大加边。
3. 在“阶段评估”粘贴独立核对过的标准答案，至少 20 个非空白字符。点击“评估各阶段”只看结果。确认原文无误后再点“确认对照并学习”。只比较文字校对前的页面读数、原图直读和预处理读数。单词纠错和手动改字不会改变处理方式。
4. 日常读图无需再勾选对照。可在“项目学习 → 处理方式学习”按引擎查看每条记录、暂停、恢复或撤回。这里切换记录列表不会改变所选 OCR。要改正一份已确认的答案，先撤回记录，再对照同一张图。

## 小字与粘连行

1.1.0a8 会检查相邻小字行是否被少量笔画连在一起，并使用分开的行高查找历史记录。原有记录保留原分组。若早期确认的图片本身分错组，可撤回后重新确认。Windows 桌面默认页面流程可用同一引擎额外复读最多四次，独立预处理和单次直读保持原有调用方式。原图对照选项仍会另外增加两次识别。[多字体实测](../../../benchmarks/windows-multifont.md)

## 何时切换

同一个项目、引擎和处理模式分开统计。程序在识别前按正文笔画所在行的估计墨迹高度分组，界限为 9、12 和 18 像素。这是读入图片中的高度，与缩放前字号可能不同。程序跳过检测出的多栏、表格、暗底、独立短数值及其他不适合的版面。

直读或预处理必须同时满足三个条件，才会替代默认流程。

- 至少三张不同图片的字符错误数减少。
- 同组已确认图片中没有任何一张错误数增加。
- 同组总错误数的减少量除以标准答案总字符数，至少为 0.5%。

两种候选都合格时选总错误更少的方式，平局时保留默认流程。每张图片按解码后的像素去重。新对照显示退步时，该方式从下一次读图起失去资格。历史表现不能保证下一张图也会受益，请核对重要数字。桌面版采用反馈选择后会提示复核。若候选失败、无读数或有警告，则回到同一引擎的默认页面流程。

本机 `local-data/processing.sqlite3` 保存项目、引擎、处理方式、暂停状态、像素指纹、字高组、字符及错误数、记录编号和时间。不会保存图片、文件名、识别全文或标准答案。相同图片可以通过指纹关联。备份时请一并保护这个明文数据库和 `learning.sqlite3`。更换引擎模型或语言后，建议换项目重新积累对照。

## Windows OCR 小字试验（1.1.0a6 历史基线）

每档用 Segoe UI 按原始字号渲染三行英文，再把宽高各缩至 50%。每档 6 张校准图用已知原文模拟明确确认，其余 18 张只评测。校准和评测使用不同句子，评测组内复用句子并轮换行序。每档评测共 1,887 个非空白字符。评分在文字校对之前进行。

| 原始字号 | Python 单引擎默认 | 始终预处理 | 单引擎按反馈选择 | 桌面页面默认 | 页面按反馈选择 |
|---|---:|---:|---:|---:|---:|
| 13 px | 14.47% | 94.81% | 94.81% | 94.81% | 94.81% |
| 16 px | 64.49% | 95.71% | 95.71% | 95.71% | 95.71% |
| 20 px | 92.58% | 98.83% | 99.58% | 98.83% | 98.83% |

Python 单引擎基线是 `Pipeline(OCR.windows())` 的默认模式，桌面基线是固定 Windows OCR 的自适应页面流程。13、16 px 的单引擎均选择了预处理，20 px 有 7 张选择预处理，11 张保留默认。20 px 的单引擎选择比始终预处理少错 14 个字符。桌面流程在三档均未触发切换，正确率持平。此小样本试验不能代表其他字体、引擎或真实文档的收益。历史网页截图及独立组另见[回归实测](evaluation.md)。

## English guide

Small connected components can reveal short lines joined by faint strokes. This affects the height group used for new reads. Older records keep their stored group. The desktop Windows OCR page workflow can add up to four same-reader passes on small text. [Measurements](../../../benchmarks/windows-multifont.md#english-notes)

In fixed mode, select Windows OCR, native Tesseract, Tesseract.js, PP-OCRv5 or a [compatible existing reader](existing.md#english-guide). Opt in before picking a PNG to run two additional passes with the same reader. Under **Stage evaluation**, supply an independently checked reference with at least 20 non-space characters. Scoring alone saves nothing. **Confirm comparison & learn** records the three error counts before spelling review. Under **Learning → Processing history**, pause or resume a reader and undo individual examples. Automatic mode and vision readers keep their existing behavior.

Choices are scoped to a project, reader, preparation mode and ink-height range. A candidate needs three distinct wins, no losses and a pooled gain of at least 0.5 percentage points against the default. If eligible methods tie, the default stays in use. The desktop app retries with its usual page workflow on a failed, empty or flagged candidate. The local unencrypted database stores identifiers, timestamps, pixel fingerprints and counts. No images or passages are stored.

The table reports the earlier 1.1.0a6 baseline. It compares default single-reader Python, unconditional preparation, learned single-reader selection, default desktop routing and learned desktop selection. Each size used six simulated confirmations and 18 held-out images with repeated sentences within the test group. The desktop workflow never switched on these images. The single-reader result beat unconditional preparation only at 20 px.

## Python

Use a stable, non-secret reader ID specific to the model and language. Use different IDs for different configurations. The following calibration makes three reads. Only call `confirm` after verifying the reference. For everyday recognition, `history.run` selects one method before calling your reader. It propagates reader failures without an extra request. Use a single reader, the default pipeline preprocessing setting and an original image.

~~~python
from pathlib import Path
from adaptive_ocr import OCR, Pipeline, ProcessingHistory

history = ProcessingHistory("choices.sqlite3", project="manuals",
                            reader="windows-en-single", mode="windows")
with OCR.windows() as engine:
    pipeline = Pipeline(engine)
    source = Path("checked.png").read_bytes()
    baseline = pipeline.run(source)
    pair = Pipeline(engine, preprocessing=history.mode).evaluate(source, compare_direct=True)
    answer = Path("checked.txt").read_text(encoding="utf-8-sig")
    record_id = history.confirm(source, baseline=baseline.reading,
                                direct=pair.direct.reading, prepared=pair.result.reading,
                                reference=answer)
    result, choice = history.run(pipeline, "next.png")
    print(choice.method, choice.reason, result.text)
    # history.retract(record_id)
    # history.pause(True)
~~~

For an existing callable, use the same input format and extraction function on both pipelines. Available preparation modes are `windows`, `enlarge` and `pad`. Inspect `history.snapshot()` for counts and record IDs. An unseen group uses the original default. The CLI continues to evaluate without recording processing choices.
