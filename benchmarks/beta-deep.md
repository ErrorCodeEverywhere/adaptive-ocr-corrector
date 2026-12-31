# Adaptive OCR Corrector 1.1.0b2 · Beta 深度稳定性验收

[English notes](#english-notes) · [安装与回退](../BETA.md) · [早期 15 分钟测试](../BETA.md#验收范围与限制)

## 连续识别与内存

2026 年 12 月 19 日，在同一台 Windows x64 电脑上，为每版分别启动独立的本机服务、识别进程和 PowerShell。每版用同一个固定的 Windows 英文 OCR 工作进程读取 400 张 50% 缩放的 13 px 多字体图片，每轮打乱顺序。逐页核对原文、读数和自动校对预览，基准为测试前保存的输出。每轮额外提交一张坏图，最后再用一张正常图片确认可恢复。

| 指标 | 1.1.0b1 | 1.1.0b2 |
| --- | ---: | ---: |
| 连续识别时长，不含空闲 | 2 小时 10 分 44 秒 | 2 小时 7 分 33 秒 |
| 有效识别 | 100,000 | 100,000 |
| 有效图片失败 / 与基准不一致 | 0 / 0 | 0 / 0 |
| 正确拒绝的坏图 | 250 / 250 | 250 / 250 |
| 单页耗时中位数 / P95 | 73.66 / 105.19 ms | 71.97 / 104.00 ms |
| 第 5 至 15 分钟私有内存中位数 | 282.9 MiB | 285.5 MiB |
| 最后 10 分钟私有内存中位数 | 296.6 MiB | 298.7 MiB |
| 私有内存采样峰值 | 324.8 MiB | 325.0 MiB |
| 空闲 60 秒期间私有内存中位数 | 277.0 MiB | 274.4 MiB |
| 结束后仍在运行的测试进程 | 0 | 0 |

两次长测时间有重叠，另有其他测试并行运行。表中时延用于观察负载，不能直接比较两版速度。坏图、恢复探针和独立诊断均不计入有效识别数。重复图片用于检查稳定性，无法代替独立准确率测试。

![两版 Windows OCR 每五分钟私有内存中位数。左图为三个进程合计，右图为 PowerShell。](beta-memory.svg)

约每 5 秒采样，先按同一时刻相加，再计算中位数和峰值。私有内存按进程专用的提交内存统计，与实际驻留的工作集不同。过滤安装探测、控制台和浏览器。图中每点代表一个至少有 55 次完整采样的 5 分钟时段。两图纵轴范围不同，原表保留最后一个短时段。用第 60 分钟后各完整时段中位数的两两斜率中位数估计变化趋势。

- 首小时后 PowerShell 私有内存仍有轻微增长，b1 约 +1.57 MiB/小时，b2 约 +2.94 MiB/小时。空闲后两版合计私有内存均回落至第 5 至 15 分钟的水平以下。两版都没有检测到工作进程重启。b2 三进程合计句柄中位数从 996 降至 938，线程数中位数保持在 25。没有发现随页数持续累积的句柄或线程。两小时观察仍不能排除更慢的泄漏。
- 另用 b1 追踪 3,200 次识别。每 400 次检查一次，最后六轮 Python 跟踪对象均为 44,153 个，抽查的图像弱引用已释放。最后一次回收后，追踪期间新增且仍存活的 Python 分配约为 77 KiB。该工具无法统计全部原生分配。
- 在独立的 b2 诊断副本上运行 3,602 秒，完成 44,800 次。每 100 次采集 PowerShell 的 .NET 托管堆，完整 5 分钟时段的中位数为 10.8 至 11.6 MiB。仅在诊断结束时强制回收，托管堆从 10.2 降至 8.0 MiB，私有内存约 124 MiB，几乎未变。正式长测未强制回收，也未定时重启进程。

[逐轮记录 b1](b1-stability.csv) · [b2](b2-stability.csv) · [内存、工作集与句柄 b1](b1-resources.csv) · [b2](b2-resources.csv) · [首图配对数据](beta-first-page.csv)

## 断线恢复和大批量导出

在 Chrome 导入 10,000 份带答案的文本和 100 份损坏的 JSON。第 2,001 次请求模拟会话失效，队列暂停。保存任务副本并重启，先验证被篡改的副本会被拒绝，再从原副本续跑 8,100 份。逐项核对已完成的 2,000 条记录、10,000 份 TXT、JSON 和 CSV。全部有效文本和评分符合预期，100 个错误均独立列出。旧版恢复时会丢失值为 `null` 的 `processing` 字段，b2 保留了原始字段。

| 内存口径 | b1 | b2 |
| --- | ---: | ---: |
| 10,000 条结果单独导出 ZIP，进程峰值工作集中位数 | 219.0 MiB | 49.3 MiB |
| 同一导出任务耗时中位数 | 1.48 秒 | 1.91 秒 |
| 完整浏览器流程中，本机服务采样峰值工作集 | 103.2 MiB | 57.4 MiB |
| 同一流程中，Chrome 与本机服务合计工作集采样峰值 | 1,079.8 MiB | 1,095.8 MiB |

单独导出用同一批约 17.74 MB 数据，两版各启动三个新进程，交替测试，校验全部 TXT、JSON 和 CSV。b2 逐页读取和压缩 JSON，峰值工作集下降约 77.5%，耗时增加约 0.43 秒。浏览器测试使用同一脚本，每秒采样。含 Chrome 的合计工作集峰值在这组对照中增加 16.0 MiB。早期一次 b1 试跑为 1,161.9 MiB，差异超过两版之间的差距。共享内存可能重复计入，瞬时峰值可能漏采，不能据此断言整个应用更省内存。早期脚本把主动注入的 HTTP 409 误报为失败。修正脚本后两版均重测通过。

导出请求和任务清单仍各限 64 MiB。任务副本含原始文件和参考答案，需妥善保管。完全关闭窗口前请主动保存。未验证断电后自动恢复。

## 首次读图和兼容性

固定选择 Windows OCR 并提交图片后，程序可在加载图像库和解码期间启动 Windows OCR。选择其他引擎或只校对文字时，不会因此启动 Windows OCR。

用打包后的后端对 12 张相同图片做配对测试。每张图在每个版本中启动一个新进程，交替测试顺序，读取两次。首图计时从发起识别到收到结果，不含安装和浏览器操作。b2 在 12 组中均较快，[首图耗时中位数](beta-first-page.csv)从 1.86 秒降至 1.32 秒，下降 29.0%。第二次读图中位数为 93.24 和 86.26 毫秒。原文、读数、引擎、警告和复核标记一致。另一轮开发环境对照的第二次读图为 90.55 和 98.67 毫秒。长测同时运行，不能据此认定热启动提速。

- 用原有 EasyOCR 英文模型及 Umi-OCR Rapid 本地服务实测检测、配置重载、单图和批量识别。没有下载或复制模型。EasyOCR 英文断行和标点仍需校对。RapidOCR、Tesseract.js、引擎失效回退、项目备份与恢复均通过本机回归。
- 从 a11 和 b1 保存的图片任务中恢复人工确认、校对文本和参考答案。损坏的副本会被拒绝。固定引擎与自动选择模式均有批处理测试。
- Windows 英文 OCR 的连续运行结果仅适用于这套设备和负载。尚未对第三方引擎、其他语言、超大扫描件或低内存设备做相同时长的验证。

## 在本机复测

完整解压 Windows ZIP，在安装包目录运行。第一条命令只需随包 Python。第二条需要另外一个已有 `psutil` 的 Python 环境，使用随包 Python 执行识别。两种方式任选其一。输入应为非敏感 PNG，报告路径或输出文件夹须为新路径。

~~~bat
runtime\python.exe -I -B -X utf8 benchmarks\soak.py "D:\OCR\samples" "D:\OCR\passes.jsonl" --passes 1 --minutes 120 --pages 100000 --idle 60
python -B benchmarks\soak_resources.py "D:\OCR\samples" "D:\OCR\memory-run" --minutes 120 --pages 100000 --idle 60
~~~

工具会在轮数、时长和有效识别数都达标后完成当轮，额外核对一次正常图片，再空闲 60 秒。时长是下限。复测工具以首轮为基准，记录每轮变化和异常，不能用来判断准确率。带监测的版本另存 `samples.csv` 和 `windows.csv`，分别记录约 5 秒一次的进程采样和每 5 分钟的中位数与峰值。安装检查可能短暂启动另一组进程，查看 `generation` 可区分。报告不保存图片、文件名或识别文本。

## English notes

Each build completed 250 shuffled passes over 400 images in one long-lived Windows OCR session. All 100,000 valid reads per build matched the frozen raw, reading and preview outputs. Each build rejected all 250 deliberately invalid images and read a valid image afterwards. These are repeatability checks on one machine. The runs overlapped, so their latency figures are unsuitable for ranking builds. The images do not count as new accuracy samples.

The chart shows five-minute medians of private memory in MiB. The left panel sums the controller, worker and PowerShell at each sample. The right panel isolates PowerShell. Both runs finished without residual workers. PowerShell private memory still rose slightly after the first hour. Slow leaks and different workloads remain possible.

On the same 12 images, median time to the first Windows OCR result fell from 1.86 to 1.32 seconds, with identical readings and review flags. A separate text batch resumed after 2,000 of 10,100 files. All 10,000 valid results were checked and 100 damaged files were isolated. In three isolated ZIP export trials per build, median peak working set fell from 219.0 to 49.3 MiB. Median export time rose from 1.48 to 1.91 seconds. Including Chrome, total sampled peak working set went from 1,079.8 to 1,095.8 MiB in the paired runs. Browser memory varied between runs.

To repeat the test, run either command above from the extracted Windows package. The first uses only bundled Python. The second requires a separate Python with psutil and records resource samples. Use non-sensitive PNG inputs and a new output path. The tool compares subsequent passes with the first pass and finishes the current pass once both limits are met. The release test used a separate, frozen reference. Back up projects and save jobs before upgrading. This local candidate has not been published.
