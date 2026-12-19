# 批处理 / Batch processing

[Windows 操作](#windows-操作) · [Python](#python) · [CLI](#cli) · [English guide](#english-guide)

## Windows 操作

1. 解压 Windows 包并打开 `Install.cmd`，进入“批处理”。图片沿用已保存的固定引擎或智能自动设置。若已用其他软件识别，选“已有 OCR 文字校对”，无需安装图像引擎。
2. 选择当前项目，拖入多个文件或点击“导入文件夹”。文件夹会包含子目录。每次选择都会替换当前批次，请先导出需要保留的结果。列表按相对路径和文件名中的数字排序。
3. 如有标准答案，可按下表命名，或在处理后“添加答案文件夹”。点击“开始批处理”。暂停会等待当前文件结束，再次点击可继续。损坏文件单独标为失败，其余文件继续。本机服务连接中断时，队列暂停并保留未处理的页面。点击“重试失败项”只处理失败的文件。
4. 筛选“待复核”，查看原图、原始读数、页面读数和自动校对结果。相同文本只展示一次。在“导出文本”中修改，再点“确认并下一项”。可恢复自动校对，也可只改答案并更新评分。修改和评分不会写入项目学习记录。
5. 若多页有相同误读，展开“批量查找与替换”。预览匹配后再应用。查找区分大小写，按字面匹配，包括单词内部和编号，作用于本批次所有已处理且未确认的页面，不受列表筛选限制。支持撤销最近一次替换，之后另行确认或修改的页面会保留。
6. 选择导出格式。未确认时使用最近保存的文本。未保存的编辑须先确认或恢复。默认只在当前窗口保留进度，关闭、刷新或清空前请保存任务或导出。暂停后可先导出已完成部分。继续时请沿用原项目、名单模式和读图设置。

### 关闭后继续

暂停后确认或恢复未保存的编辑，点击“保存任务副本”。确认后浏览器会下载一个未加密的 `.ocrjob` 文件，包含输入文件、保存的结果、进度和已配对的标准答案。重启后在“批处理”点击“打开保存的任务”，选择可信的任务副本。程序检查清单和每个输入的完整性，重新计算已有页面的评分，不重跑已完成的识别。请切回原项目、名单模式和读图设置，点击“继续处理”。此功能不会保存学习数据库、引擎文件或撤销历史。

任务仅在手动保存时更新。它适用于在同一安装中继续未完成的工作。任务清单最多 64 MiB，原文件单独附在清单后。请保护任务文件，不要将它作为普通结果报告分享。完整性校验不能证明来源可信。

### 文件和标准答案

| 用途 | 示例 | 要求 |
|---|---|---|
| 图片 | `A/page2.png` | PNG、JPEG、BMP、WebP、TIFF，单帧，不超过 20 MiB、1,600 万像素 |
| 已有识别结果 | `B/page2.json` | UTF-8 TXT、[支持的 JSON](adapters.md)、Tesseract TSV，每份最多 2 MiB |
| 与输入放在一起 | `A/page2.ref.txt` | 只把以 `.ref.txt` 结尾的文件当作同目录答案 |
| 独立答案文件夹 | `answers/A/page2.txt` | 选择 `answers` 文件夹，保留与输入相同的子目录结构 |
| 同目录有同名异格式输入 | `A/page2.png.ref.txt`、`A/page2.jpg.ref.txt` | 优先按完整文件名匹配，重名且无法区分时跳过评分 |

每段文字、预览和答案最多 12,000 个字符。答案文件使用 UTF-8，最多 64 KiB。答案用于本机评分，不会送给 OCR 或写入学习库。普通结果报告不附答案，手动保存的任务副本会包含已配对答案。缺失、冲突或无效的答案不会计为零分。可逐页补充答案，不需要重新识别。TIFF 需要单帧，浏览器内不显示 TIFF 原图。

按[阶段评估规则](evaluation.md)计算字符编辑距离，忽略空白，保留大小写和标点。每个阶段与上一阶段比较。页面计数按原始读数与导出文本的错误数判断改善、持平和退步。不同字体或尺寸不会平均成一个正确率。

### 导出内容

| 格式 | 内容 |
|---|---|
| ZIP | `results.json`、`report.csv` 和每个成功文件对应的 `text/编号-文件名.txt`。编号对应 CSV 行中的 index，可区分子目录中的同名输入 |
| CSV | UTF-8 带 BOM 的逐页评估表，含状态、引擎、各阶段错误数和正确率、修复、新增错误、耗时与失败原因。change_pp 为导出文本相对原始读数的百分点变化 |
| JSON | 完整文本、分阶段统计、处理状态和复核标记。保留 raw、reading、preview、final 四份文本 |
| TXT | 按顺序合并成功页面的导出文本，用相对文件名分隔。失败与待处理项只在结构化报告中列出 |

桌面端逐个在本机传输输入文件，读取进程按需加载并在本轮复用引擎。文件列表请求上限 4 MiB，单次导出请求上限 64 MiB，按序列化后的结果计算。超大批次可拆分文件夹或使用 Python。导出包包含文件名和识别内容，请按原文件的保密要求保存。

## Python

~~~python
from pathlib import Path
from adaptive_ocr import OCR, OCRRouter, Pipeline, export_batch, run_batch

with OCR.windows() as reader, OCRRouter({"windows": reader}, strategy="adaptive") as router:
    pages = run_batch("images", pipeline=Pipeline(router), references="answers",
                      progress=lambda i, n, row: print(i, n, row["status"]))

with Path("review.zip").open("xb") as output:
    output.write(export_batch(pages))

# Existing exports require no image packages.
texts = run_batch("ocr_exports", kind="text")
~~~

A caller-owned pipeline stays open. Image inputs reach the pipeline as orientation-corrected BGR frames. For a callback that accepts PNG bytes or a file path, set the corresponding pipeline input format. Pass `cancel=event.is_set` to stop between pages. The Python function returns completed and failed rows up to that point. To score a manual edit, change `row["final"]` and set `row["evaluation"] = score_page(row, reference)` using `score_page` from `adaptive_ocr`. Use `plan_batch` with relative names to inspect pairings before a run.

## CLI

~~~console
adaptive-ocr-pipeline batch images review.zip --engine windows --references answers
adaptive-ocr-pipeline batch ocr_exports report.csv --text-input
adaptive-ocr-pipeline batch images report.json --engine tesseract --executable "D:\OCR\tesseract.exe"
~~~

From an extracted Skill use `python scripts/pipeline.py` in place of `adaptive-ocr-pipeline`. Output must be a new file. Keep it outside the input tree to avoid importing an old report in future runs. Windows OCR uses the adaptive page workflow unless a preparation mode is specified. To use a trusted Umi-OCR v2 service, choose `--engine umi --port 1224` or specify the configured local port. The CLI reports counts on stdout and progress on stderr. Exit 1 indicates a partial run with failed files after the report was written. Inspect the summary for reference errors. The desktop app applies the chosen project, while the CLI uses general correction. For project-specific Python review, supply your configured corrector to the pipeline.

## English guide

Choose **Batch** and either **Read and correct images** or **Review OCR exports**. Select multiple files or import a folder recursively. Fixed mode keeps your selected reader. Automatic mode uses the allowed installed set. Text-only jobs need no reader. Inputs are single-frame PNG, JPEG, BMP, WebP or TIFF up to 20 MiB and 16 megapixels, or UTF-8 TXT, JSON and Tesseract TSV up to 2 MiB. Each passage is limited to 12,000 characters.

For `A/page.png` use `A/page.ref.txt` in the input folder or `A/page.txt` in a separate reference folder. Resolve ambiguous names with `A/page.png.ref.txt`. References are UTF-8 up to 64 KiB. Adding references after a run updates scores without rerunning OCR. Missing references leave accuracy blank. Regular result exports and learning exclude the reference text.

Pause between files or retry only failures. If a local request loses its session, the queue pauses with unfinished files still pending. Review the preview and confirm edits one page at a time. Literal replacement is case-sensitive and includes IDs and partial words across all processed, unconfirmed pages, even when the list is filtered. Undo affects only the last replacement and skips pages edited since. The session stays in memory by default. To resume later, pause and choose **Save progress**. Keep the unencrypted `.ocrjob` file private. It includes input files, saved results and matched reference text. Choose **Resume from file** after restarting. Restore the same project, reader and list settings before continuing. Completed pages are rescored without OCR. Only open trusted files. The manifest is limited to 64 MiB excluding the appended input files. Undo history and learning databases are separate. ZIP includes per-page TXT files, UTF-8 CSV metrics and JSON snapshots. Combined TXT contains successful pages only. Browser export requests are limited to 64 MiB of serialized results.
