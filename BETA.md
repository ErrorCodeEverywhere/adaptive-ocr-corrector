# Adaptive OCR Corrector · Beta 试用与回退

[新版深度稳定性验收 / Extended stability tests](benchmarks/beta-deep.md) · 以下测试数据保留 1.1.0b1 原始记录。The figures below describe the original 1.1.0b1 run.

[English notes](#english-notes) · [安装](START-HERE.md) · [批处理](skills/ocr-context-corrector/references/batch.md) · [复用 OCR](skills/ocr-context-corrector/references/existing.md)

## 首次试用

1. 将 ZIP 完整解压到新的可写目录。打开 `Install.cmd`。已有文字可直接进入“文字校对”，无需安装 OCR。只想优化图片时，选“图像预处理”。
2. 需要读图时，在“使用现有 OCR”核对来源，再点“固定使用”。先读 `examples/first-page.png`，核对三行示例文字。候选程序不附带 EasyOCR、Umi-OCR 或它们的模型。
3. 进入“批处理”导入文件夹。用 `A/page.ref.txt` 为同目录的 `A/page.png` 评分。没有标准答案的页面不显示正确率。点击“暂停”，等当前文件结束，再保存任务副本。
4. 重新启动，打开可信的 `.ocrjob`，核对原项目和引擎后继续。导出 ZIP，检查逐页 TXT、CSV 与 JSON。任务副本包含原文件、保存的结果和已配对答案，请勿将其当作普通报告分享。
5. 如需学习，在“项目学习”使用示例并确认一个词。先备份当前项目，再恢复为另一个名称。验证新旧项目彼此独立。备份和任务副本都是明文。

## 升级与回退

保留旧目录。升级前用旧版导出项目备份、保存未完成批次，退出程序。需要保存全部项目、待核记录或自定义设置时，另行保护旧版的 `local-data`。请勿将私人数据打进分发包。

在新目录启动。旧版未被识别时，可指定可信安装位置。

~~~bat
Install.cmd --reuse-from "D:\OCR\Adaptive-OCR-1.1.0a11"
~~~

核对来源后沿用设置，按需恢复项目。程序不会自动迁移学习记录。恢复时请用未占用的名称。若要回退，先导出在候选版新增的记录，关闭程序，再打开保留的旧版。两份数据库不会自动合并。

## 验收范围与限制

本机使用同一个 Windows OCR 工作进程，连续运行 907.6 秒，完成 33 轮共 13,200 次有效识别。失败 0 次，原文、读数或自动校对结果与历史结果不一致 0 次。33 次额外注入的无效图片均被拒绝。单页处理时间中位数为 66.30 毫秒，P95 为 99.67 毫秒。另有测试同时运行，这些数字不能直接与单独测量的速度排名比较。

控制进程、识别进程及 PowerShell 的合计工作集中位数从前两分钟的 261.6 MiB 变为最后两分钟的 274.9 MiB，采样峰值 301.7 MiB，约每三秒采样一次。工作集包含共享内存，未计入浏览器。尚不能判断增长是否会持续。测试期间完善了 Umi-OCR 端口检测与浏览器断线处理，长测涉及的 Windows OCR 工作进程和识别代码保持不变。

[逐轮结果](benchmarks/beta1-stability.csv) · [资源采样](benchmarks/beta1-resources.csv)

- **稳定性**。测试使用 Windows 英文 OCR、相同的 400 张图、固定引擎和单个持续工作的进程。重复运行用于检查结果漂移和资源使用，不能作为新增准确率样本。单机短时测试不能排除多小时连续使用中的故障。
- **处理器**。在同一台电脑上分别限制为 1、2、4 个逻辑处理器，并与未限制的 24 个逻辑处理器比较。每档 80 张的读数和标记与旧版一致。未模拟其他 CPU 架构、故障硬盘或内存不足。
- **第三方工具**。隔离环境实测 EasyOCR 1.7.2 的英文 CRAFT 和 English G2、Umi-OCR 2.1.5 Rapid 的本机 HTTP 服务。包括来源检测、保存后重新载入、单图和批处理。保留原程序与模型。其他语言、版本及插件需分别验证。EasyOCR 的首次加载可能较慢，标点和分行仍需核查。
- **异常恢复**。单个坏文件会单独标记。若批处理与本机服务的会话中断，队列暂停，未完成文件留在队列中。已运行完的结果只保留在当前窗口中，主动保存任务副本才能跨重启继续。若服务完全退出，重新启动并打开之前保存的副本。
- **规模**。实测浏览器导入 2,020 份文字文件，含 20 份故意损坏的 JSON。模拟会话中断后继续，2,000 份有效输出逐一核对。每份文字仍限 12,000 个字符，结果导出请求和任务清单各限 64 MiB。较大的批次请拆分或使用 Python。
- **未发布**。这是本地候选版。README 顶部指向旧版的下载链接不提供本候选包。发布前仍须确认版本、文件校验值和支持范围。

## 复现实验

在解压的 Windows 包目录，用非敏感 PNG 测试文件夹运行以下命令。使用随包图像组件、临时配置和系统英文 OCR。报告文件必须是新路径。每轮打乱顺序，比对首轮摘要，并注入一个无效输入。达到轮数和时长两个条件后才会停止，最后再检查一次正常读图。仅写出每轮计数和耗时。

~~~bat
runtime\python.exe -I -B -X utf8 benchmarks\soak.py "D:\OCR\samples" "D:\OCR\stability.jsonl" --passes 25 --minutes 15
~~~

反馈问题时，请提供版本、Windows 版本、引擎与复现步骤。先删除个人路径、识别原文和敏感数据，不要附带整个 `local-data`、任务副本或学习备份。

## English notes

Extract into a new writable folder and keep your earlier installation. Open `Install.cmd`. Check detected paths before selecting an existing reader. Review text or prepare an image without starting OCR. Try the sample PNG before running a large batch.

Back up projects and save unfinished batches before upgrading. A project restore creates a separate project. Both project JSON and portable jobs are unencrypted. Job files contain the original inputs and matched answers. A local session interruption pauses the queue. Save progress explicitly before closing the window.

One Windows OCR worker completed 13,200 reads in 907.6 seconds, with no failures or changes from the baseline across 33 passes over 400 images. All 33 additional invalid images were rejected. The combined median working set rose from 261.6 to 274.9 MiB. Longer runs are needed to assess continued growth.

The Windows checks covered processor affinity limits, failure recovery, upgrading from a11 and real EasyOCR English and Umi-OCR Rapid installations. They do not certify every device, language or plugin. The optional soak command above compares subsequent passes with the first pass. No sample text or filenames are written into its report. This candidate has not been published.
