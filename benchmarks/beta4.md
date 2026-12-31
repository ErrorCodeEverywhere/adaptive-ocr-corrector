# Adaptive OCR Corrector 1.1.0b4 · 候选版验收

[English notes](#english-notes) · [升级与回退](../BETA.md) · [b3 六小时测试](beta-extended.md)

## 后台长测

2026 年 12 月 20 日 13:09（悉尼）同时启动两个独立会话，次日凌晨完成。更新 Codex 前的两段短测没有计入。计时排除休眠，每组运行满 12 小时后完成当前轮，再让原进程空闲 60 秒。

| Windows 英文 OCR | 1.1.0b3 基线 | 1.1.0b4 低资源模式与自动保存 |
| --- | ---: | ---: |
| 持续识别（含后台节流） | 12 小时 2 分 1 秒 | 12 小时 2 分 43 秒 |
| 完整轮数 | 265 | 112 |
| 有效识别 | 106,000 | 44,800 |
| 失败 / 与基准不一致 | 0 / 0 | 0 / 0 |
| 正确拒绝的坏图 | 265 / 265 | 112 / 112 |
| 结束后残留的测试进程 | 0 | 0 |

两版使用同一批 400 张按 50% 缩放的 13 px 多字体图片，每轮打乱顺序，核对原文、页面读数和自动校对预览。每轮另测一张损坏图片，最后用正常图片验证恢复。重复读图只能检验一致性。两版在同一台电脑上共用两个逻辑处理器，均以空闲优先级运行。为让电脑可以同时做别的工作，b3 每页至少间隔 0.30 秒，b4 至少间隔 0.85 秒，系统忙时进一步放慢。调用次数的差别不能用来比较速度。

b4 每次都提交进度。同一批 400 个位置反复更新，共 44,800 次写入，模拟持续使用固定大小的任务。关闭后已检查 SQLite 完整性及 400 条末次结果的校验值和内容。这里没有测试单个数据库不断添加 44,800 个新文件。

[逐轮记录 b3](soak12-b3-stability.csv) · [b4](soak12-b4-stability.csv)

### 电脑同时使用时怎样判断内存变化

![两版 OCR 的私有提交内存和工作集，每五分钟取中位数](soak12.svg)

每 5 秒左右采样一次，按同一时刻合计控制进程、图像工作进程和 PowerShell 的数据。未计入游戏、浏览器和控制台。工作集是驻留在物理内存中的部分，会受系统调度影响。私有提交内存更适合观察进程长期保留的专用内存。两者不能相加。

| 三个进程合计 | b3 | b4 |
| --- | ---: | ---: |
| 第 5 至 15 分钟私有内存中位数 | 252.87 MiB | 248.85 MiB |
| 最后 10 分钟私有内存中位数 | 265.37 MiB | 262.99 MiB |
| 私有内存采样峰值 | 296.36 MiB | 291.99 MiB |
| 空闲一分钟期间私有内存中位数 | 269.79 MiB | 262.62 MiB |
| 工作集中位数，早段 → 末段 | 245.59 → 194.23 MiB | 243.04 → 192.91 MiB |
| 第 3 小时结束后私有内存趋势 | +0.116 MiB/小时 | +0.255 MiB/小时 |
| 相近负载时段的对应趋势 | +0.322 MiB/小时 | +0.264 MiB/小时 |
| 第 6 小时结束后私有内存趋势 | −0.116 MiB/小时 | +0.120 MiB/小时 |
| 句柄中位数，早段 → 末段 | 987 → 924 | 960 → 908 |
| 线程中位数，早段 → 末段 | 22 → 21 | 18 → 18 |

在 b4 上，末段工作集比早段少了约 50 MiB，私有内存却多了约 14 MiB。仅凭工作集回落无法判断程序释放了多少内存，也无法把波动归因于某个应用。测试期间两组 OCR 进程平均合计约占整机 CPU 的 2%，采样时系统可用内存最低约 5.25 GiB。没有观测到系统可用内存低于 2 GiB 的时段，因此不能推断重度内存压力下的表现。

图中使用 5 分钟中位数，取前 12 小时内至少有 55 次完整采样的时段。趋势取相应时段两两斜率的中位数。相近负载对照只使用整机 CPU 使用率不超过 25%、可用内存为 6 至不足 10 GiB 的采样，要求每个 5 分钟时段至少有 40 个合格点。第 3 小时后两版各有 50 个这样的时段。系统负载原始日志只留在本机。

b4 第 7 至 12 小时每小时私有内存中位数在 262.33 至 263.89 MiB 之间。同期 PowerShell 部分的趋势约为 +0.34 MiB/小时，图像工作进程约为 −0.22 MiB/小时。合计内存后段趋稳，句柄和线程没有持续累积。空闲期没有恢复到预热水平。测试没有强制回收内存或重启工作进程，也无法据此排除更慢的泄漏。

[按进程的资源采样汇总 b3](soak12-b3-resources.csv) · [b4](soak12-b4-resources.csv)

## 低资源模式

启动时只要满足以下任一条件，Windows 版就会启用低资源模式。

- 进程可用的逻辑处理器不超过 4 个。
- 物理内存不超过 8 GiB。
- 可用内存少于 2 GiB。

也可在解压目录运行 `Install.cmd --low-resource`，仅对本次启动生效。该模式限制图像处理线程，将小文本共享缓冲区上限从 16 MiB 降至 4 MiB，减少处理时的界面刷新。Windows OCR 单图进程空闲 15 秒后释放，下一次读图需重新启动。批处理仍复用工作进程。已选引擎和图片分辨率不变。

在同一台机器上分别限制为 1、2、4 个逻辑处理器，每档各读取 509 份样本。同一版本在三档下的读数、预览和复核标记均一致。限制为两个逻辑处理器时，图像工作进程峰值工作集从 298.42 降至 292.13 MiB。打包版单图进程在空闲 15.3 秒时退出，再读结果一致。限核不能模拟低内存实体机或慢速硬盘。[各档峰值和差异](cpu-limits.csv)

## 自动保存与恢复

启用自动保存后，读图或文字处理、评分、提交进度在一次本机请求内完成。识别引擎只收到输入文件。配对答案用于事后评分。批次复用 SQLite 连接，每页仍单独提交，提交成功才计入已保存页数。原件、已保存结果和配对答案以明文保留在本机，默认关闭。请在完成导出后手动删除不再需要的副本。[恢复说明](../skills/ocr-context-corrector/references/batch.md#意外关闭恢复)

### 完整浏览器流程

两版都限制在两个逻辑处理器，用同一组 10,000 份带答案的短文本和 100 个故意损坏的 JSON，开启自动保存。在第 2,001 份前关闭页面并终止测试服务，重新启动，恢复 2,000 条记录并续跑剩余 8,100 份。逐一检查已保存记录、导出文本、JSON 和 CSV。

| 每版三次完整通过的运行中位数 | b3 | b4 |
| --- | ---: | ---: |
| 从导入到退出的流程耗时 | 192 秒 | 90 秒 |
| Chrome 峰值工作集 | 916.0 MiB | 805.1 MiB |
| Chrome 峰值私有内存 | 742.1 MiB | 621.5 MiB |
| Chrome 与本机服务合计峰值工作集 | 969.5 MiB | 861.8 MiB |

六次通过的输出一致。b3 共尝试七次，一次未能启动页面，另三次出现本机静态资源加载错误。这四次保留在[测试记录](autosave-b4.csv)中，未纳入计时。b4 增加了本机服务的连接排队容量，三次均通过。运行次序有交替和补测。约每秒采样一次，可能漏掉瞬时峰值。进程工作集求和还可能重复计算共享页面。以上数据适用于这一批短文本。

### 自动保存额外耗时

另取 2,000 份带参考答案的文本，分别打开和关闭自动保存。每种配置运行三次，计时从导入完成后开始，至所有文件处理完毕、可以导出为止。开启组包含首次建立恢复副本的时间。两次 b3 资源加载失败后补测。以下为[完整运行](autosave-cost.csv)中位数。

| 版本 | 关闭 | 开启 | 两者差额 |
| --- | ---: | ---: | ---: |
| 1.1.0b3 | 11.39 秒 | 30.18 秒 | 18.79 秒 |
| 1.1.0b4 | 6.89 秒 | 12.00 秒 | 5.11 秒 |

两组中位数的差额缩小约 73%。这项差额包含界面、本机请求和数据库提交的开销，不能单独解释为磁盘写入时间。

## 混合样本与表格顺序

Windows OCR 有时先读完一列才转到下一列。b4 在可确认数字列和行中心时，使用已有文字框按行生成预览，保留原文并提示复核。检验发现两版所有 689 份输入的原始读数完全一致，以下变化来自排序。数值和单位仍须与原图逐列核对。

每份输出与参考文本经 NFC 规范化、去空白后计算编辑距离，保留大小写和标点。按类别计算字符正确率，各类分开报告。这里没有衡量表格单元格定位或数字本身的可靠性。[逐图错误数和重排标记](mixed-accuracy.csv)

| 已有材料与回归样本 | 份数 | b3 | b4 |
| --- | ---: | ---: | ---: |
| JOSS 论文 PDF 片段 | 100 | 97.94% | 97.94% |
| R 手册网页截图 | 100 | 98.96% | 98.96% |
| RFC 9110 网页截图 | 100 | 99.64% | 99.64% |
| 双栏页面 | 100 | 96.93% | 96.93% |
| 数字表格 | 100 | 32.42% | 93.26% |
| 英文旧书扫描整页 | 9 | 95.42% | 95.42% |

前五组沿用现有测试材料。表格顺序问题由其中的 100 张表格发现，修正后 99 张改善、1 张持平。扫描件选自 [old-books-dataset 的固定版本](https://github.com/PedroBarcha/old-books-dataset/tree/9a0378e1188741ac6061d51adac5a9eef1c59d20)，从十组 300 dpi TIFF 中各选排序居中的一页。b027 超出 20 MiB 输入上限，未计入，余下九页与数据集参考文本比对。样本量不足以代表一般扫描件。

| 冻结规则后另行生成的验收样本 | 份数 | b3 | b4 | 改善 / 持平 / 退步 |
| --- | ---: | ---: | ---: | ---: |
| 左对齐表格 | 60 | 21.15% | 94.07% | 56 / 4 / 0 |
| 数字右对齐表格 | 60 | 21.52% | 58.55% | 33 / 27 / 0 |
| 三栏正文 | 60 | 98.96% | 98.96% | 0 / 60 / 0 |

这 180 张为程序生成的浏览器截图，使用不同字体、行数、列数及对齐方式。另有先前参与调试的 120 张合成图未计入。部分右对齐表格未通过几何检查，仍会保留列优先顺序。这类表格不宜未经复核直接用于计算。


## English notes

Both builds ran continuously for more than 12 hours on the same two logical CPUs at idle priority. All 106,000 b3 reads and 44,800 b4 reads matched the stored results for 400 repeated images. The slower submission rate on b4 was intentional. Its 44,800 page commits updated the same 400 recovery records. The final database checks passed and no test processes remained.

The chart shows five-minute medians of private memory and working set. In the last six hours b4 private memory rose by about 0.12 MiB per hour. The working set fell by about 50 MiB from the early window to the last ten minutes. No sustained handle or thread buildup was observed. The test did not cover severe system memory pressure and cannot rule out slower leaks.

Low resource mode limits image processing threads, releases the idle single-image Windows OCR worker after 15 seconds and leaves your selected engine in place. On the same PC, each build produced identical results across 509 inputs with one, two and four available logical CPUs. These runs do not simulate all the limitations of a low-memory PC.

With autosave on, median time for a 10,100-file recovery and export test fell from 192 to 90 seconds. The medians cover three completed trials per build. Four additional b3 trials had startup or resource errors. In a separate test with 2,000 text files, the difference between autosave on and off fell from 18.79 to 5.11 seconds. Local recovery copies contain unencrypted files and answers.

On a separate set of synthetic screenshots, character accuracy rose to 94.07% for left-aligned tables and 58.55% for tables with right-aligned numbers. The original OCR readings were identical. Check all values against their headings before using them. This local candidate has not been published.
