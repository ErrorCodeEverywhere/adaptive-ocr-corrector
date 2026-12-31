# Adaptive OCR Corrector 1.1.0b3 · 长时间运行与批处理验收

[English notes](#english-notes) · [b2 两小时基准](beta-deep.md) · [升级与回退](../BETA.md)

## Windows OCR 连续运行

2026 年 12 月 19 日至 20 日，两版在同一台 Windows x64 电脑上各用独立的数据目录、控制进程、识别进程和 PowerShell。固定使用 Windows 英文 OCR，重复读取 400 张半尺寸、13 px 多字体图片。每轮打乱输入顺序，逐页核对原文、页面读数和自动校对预览。比较基准为测试前已保存的逐图输出。

| 指标 | 1.1.0b2 | 1.1.0b3 |
| --- | ---: | ---: |
| 识别时长，不含空闲观察 | 6 小时 15 分 08 秒 | 6 小时 00 分 19 秒 |
| 完整轮数 | 844 | 806 |
| 有效图片识别次数 | 337,600 | 322,400 |
| 识别失败 / 输出变化 | 0 / 0 | 0 / 0 |
| 额外拒绝的坏图 | 844 / 844 | 806 / 806 |
| 单页中位数 / P95 | 64.63 / 97.56 ms | 64.95 / 98.06 ms |
| 识别进程重启 / 退出后残留进程 | 0 / 0 | 0 / 0 |

每轮末尾插入一张无效图片，最后再识别一张有效图片验证恢复。这些额外请求不计入有效次数。两个版本的运行时间重叠，部分时段还在测试浏览器和其他引擎。耗时受并发负载影响。重复识别验证输出稳定性，不能推断新样本准确率。

[逐轮记录 b2](extended-b2-stability.csv) · [b3](extended-b3-stability.csv)

## 内存是否持续增长

![Windows OCR 私有内存每五分钟中位数。左图为三个进程合计，右图为 PowerShell。](beta-extended.svg)

| 合计指标 | b2 | b3 |
| --- | ---: | ---: |
| 第 5 至 15 分钟私有内存中位数 | 280.9 MiB | 283.5 MiB |
| 最后 10 分钟私有内存中位数 | 307.3 MiB | 304.5 MiB |
| 私有内存采样峰值 | 336.4 MiB | 338.4 MiB |
| 空闲 60 秒期间私有内存中位数 | 295.3 MiB | 297.3 MiB |
| 第 3 小时后私有内存趋势 | +0.75 MiB/小时 | +1.04 MiB/小时 |
| 其中 PowerShell 私有内存趋势 | +0.71 MiB/小时 | +0.96 MiB/小时 |
| 句柄中位数，早段 → 末段 | 990 → 939 | 994 → 937 |
| 线程中位数，早段 → 末段 | 25 → 25 | 24 → 26 |

b3 每小时合计私有内存中位数依次为 291.8、297.3、298.9、302.4、303.1 和 304.3 MiB。增长主要集中在前段，后段仍有小幅抬升。停止识别后内存回落，但一分钟内没有回到早段水平。未发现句柄或线程随页数持续累积。此次结果无法区分缓存、分配器保留和缓慢泄漏。本轮没有在产品中加入强制回收或定期重启。

约每 5 秒读取进程私有提交内存、驻留工作集、句柄和线程。b2 和 b3 各有 4,497 和 4,319 组完整采样，最大间隔 6 秒。先在同一时刻求和，再计算时段中位数与峰值。合计不含安装探测、控制台、浏览器或其他测试进程。图中两侧刻度不同，每个点为至少 55 次采样的 5 分钟时段中位数。趋势为第 3 小时结束后这些点两两斜率的中位数，各进程斜率不能直接相加。短尾段保留在 CSV。空闲期结束后关闭会话，4 秒后检查采样过的进程是否仍在运行。

[内存、工作集、句柄与线程 b2](extended-b2-resources.csv) · [b3](extended-b3-resources.csv)

## 浏览器大批量处理

用同一份文件夹分别测试 b2 和 b3，各运行三次。每次在新的 Chrome 实例中导入 10,000 份文本和对应答案，另有 100 个故意损坏的 JSON。第 2,001 个请求模拟会话中断，保存并关闭，重新打开，拒绝一份篡改的任务副本，再恢复原副本，续跑 8,100 份，导出并逐项核对。六次运行都得到相同的文本、评分和失败清单。比较时忽略版本和用时。

| 三次运行中位数 | b2 | b3 | 下降 |
| --- | ---: | ---: | ---: |
| Chrome 峰值工作集 | 1,061.8 MiB | 819.8 MiB | 22.8% |
| Chrome 峰值私有内存 | 865.0 MiB | 602.2 MiB | 30.4% |
| Chrome 与本机服务合计峰值工作集 | 1,115.1 MiB | 877.7 MiB | 21.3% |
| 流程耗时 | 206 秒 | 110 秒 | 46.6% |

约每秒采样，取同一时刻的进程合计，再取每轮峰值。工作集可能重复计算共享页面，也可能漏掉瞬时峰值。上述三组对照关闭了自动保存。耗时包含导入、模拟中断、手动保存、恢复、导出和关闭等操作。样本是短文本，不宜用这个百分比估计图片或长文档的收益。

b3 为至少 256 个、合计不超过 16 MiB 的文本文件列表共用一块缓冲区，只预读已选中且未超限的输入和配对答案。恢复小型文本任务时可以直接引用文件的字节范围。保存任务时分段生成清单，刷新列表时一次扫描统计页数。较大的输入沿用逐文件读取。

[三组对照和自动保存实测](browser-batches.csv)

## 意外关闭测试

另用同一批文件开启自动保存。第 2,001 个请求前终止测试服务并关闭窗口，未手动导出任务。重启后恢复 2,000 条记录，完成剩余 8,100 份。10,000 份有效输出和 100 个错误与基准一致。该次完整流程耗时 232 秒，Chrome 峰值工作集 884.6 MiB。逐页落盘需要额外时间，测试流程有差别，不能仅用两次耗时相减估计写盘成本。

小批次还测试了 81 份文本和 20 张图片。移走原始文件夹后分别找回 33 条和 5 条进度。第二次重启仍能找回人工修改和评分。用完后删除副本，重启不再显示恢复入口。测试覆盖进程中断、损坏数据、旧窗口写入冲突和任务恢复，未模拟断电或硬盘损坏。

[自动保存操作和隐私说明](../skills/ocr-context-corrector/references/batch.md#意外关闭恢复) · [升级与回退](../BETA.md)

自动保存默认关闭。启用后，每个数据目录保留一份未加密的本机副本，包括原件和已配对的答案。清空或导出不会删除它。处理完敏感文件后请点击“删除恢复副本”。初始副本最多 512 MiB，清单和增量记录各限 64 MiB。未经确认的草稿和正在处理的那一页可能需要重做。

## 第三方引擎

在本机已有的隔离安装中，固定选择一个引擎，交替读取 `examples/first-page.png` 和 `examples/papers/birds-144.png`。同一引擎以首轮结果为基准，比较原文、读数、预览、警告、复核标记和引擎选择。每 100 次和测试结束时注入坏图，最后检查下一张正常图片。没有下载模型。RapidOCR、EasyOCR 的模型文件在测试前后哈希一致。各引擎版本和测试时段不同，不能按次数给速度或准确率排名。

| 固定引擎 | 连续时长 | 有效识别 | 输出变化 | 额外拒绝坏图 |
| --- | ---: | ---: | ---: | ---: |
| RapidOCR 3.10.1 | 3,616 秒 | 874 | 0 | 9 |
| EasyOCR 1.7.2 英文 | 3,604 秒 | 1,292 | 0 | 13 |
| Umi-OCR 2.1.5 Rapid，修正后 | 3,600 秒 | 17,398 | 0 | 174 |

[第三方引擎每 5 分钟资源中位数](beta3-readers.csv)。只纳入在该次运行中至少 65% 的采样时刻出现的进程，并剔除控制台。Umi-OCR 本机服务单列，采样起点与客户端略有不同。RapidOCR 和 EasyOCR 的长测基于 b3 的早期测试包，后续改动涉及恢复和 Umi-OCR 超时处理。

### Umi-OCR 的两次失败与复测

1. 第一次运行在至少 980 次成功识别后出现通用读取错误，具体原因不明。直接调用 2,200 次未复现，两次完整复测分别成功读取 12,886 和 14,502 次。
2. 增加分阶段错误提示后，另一次运行在至少 11,420 次成功识别后出现服务配置查询超时。当次尚未提交图片。这能定位第二次故障发生的阶段，无法证明两次失败同源。
3. 现在只对超时的只读配置查询重试一次，仍使用原端口和原时间预算。默认 30 秒内先等最多 5 秒，超时后用剩余时间重新检查。第二次返回的配置也必须兼容。图片提交超时不会重发。固定选择 Umi-OCR 时，超时会停止该页后续分区请求，用户可在检查服务后重试失败项。
4. 打包版连接本机模拟服务，第一次检查超时后成功重查，只提交一次图片。持续检查超时时发出两次检查、零次图片请求，用时约 30 秒。识别本身超时时只提交一次图片，约 30 秒返回失败。三种场景都可以继续读取正常图片。表中 Umi-OCR 一行只包括修正后用真实服务完成的独立长测，不能保证第三方服务今后永不超时。

## 本机兼容性与复测

b3 的 6 小时测试启动后补充了 Umi-OCR 的超时提示和处理逻辑。Windows OCR 的识别算法没有改变。本地候选包加入补丁后，又用相同的 400 张图片跑了 10,000 次 Windows OCR，逐页结果一致。单独复核从 a11、b1 和 b2 恢复任务、拒绝损坏任务、保留人工校对、项目备份和恢复、已有读图引擎失效后的设置回退，以及 Python wheel 的独立运行。

在完整解压的 Windows 包目录运行下面的命令。请使用非敏感 PNG 和新输出目录。监控脚本需要一个已有 psutil 的独立 Python 环境，识别仍由包内 Python 执行。工具在满足两个下限后完成整轮，默认比较首轮与后续结果。仅重新执行此命令时，比较基准与本次的既有记录不同。

~~~bat
python -B benchmarks\soak_resources.py "D:\OCR\samples" "D:\OCR\six-hours" --minutes 360 --pages 100000 --idle 60
~~~

## English notes

The Windows OCR sessions ran for 6 h 15 min on b2 and 6 h on b3. All 337,600 and 322,400 valid reads respectively matched the frozen outputs. Both used the same 400 images, so this test measures repeatability. It provides no new accuracy estimate. The runs overlapped on one machine. Subsequent Umi-OCR timeout handling was checked separately, followed by 10,000 more Windows OCR reads.

The chart shows median private memory in five-minute windows. The left panel sums the controller, worker and PowerShell, and the right isolates PowerShell. Three hours into the b3 run, the remaining trend was about +1.04 MiB per hour across the three processes. Memory fell during the idle minute. No sampled workers remained after exit. Slower growth remains possible.

Three paired runs with 10,100 text files each reduced median sampled peak Chrome working set from 1,061.8 to 819.8 MiB. The workflow took 206 seconds on b2 and 110 seconds on b3 with autosave off. A separate autosave run recovered 2,000 records after the service was terminated, then completed all 8,100 remaining files. It took 232 seconds. Opt-in recovery copies contain unencrypted inputs, references and saved results. Delete them when no longer needed.

RapidOCR, EasyOCR and Umi-OCR each completed a one-hour local run. Earlier Umi-OCR runs included one unexplained failure and one confirmed timeout during the read-only options check. The latter now gets one bounded retry. Images are never automatically resent after a timeout. These results cover only the tested installations. The local candidate has not been published.
