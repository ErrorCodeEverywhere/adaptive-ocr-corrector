# Windows OCR · 小字复读耗时 / Small-text latency

[逐图计数与耗时](windows-speed.csv) · [复算脚本](windows_speed.py) · [多字体方法与局限](windows-multifont.md) · [English notes](#english-notes)

在同一台 Windows 电脑上，1.1.0a11 和 1.1.0a10 的 1,682 张既有回归图逐张对照。原始读数、页面预览、校对文本、首读行框、复核标记和错误数均一致。两批 13 px 十字体图片分别节省 54.73% 和 55.36% 的单图中位耗时。

## 同图配对

每组随机打乱图序，逐张交替先后顺序。两个版本各自预热并复用 Windows 英文 OCR，采用相同的自适应页面流程和严格复核。每张图每个版本各运行一次。计时从解码后的 BGR 图片进入 Pipeline 开始，含文字校对，不含启动、浏览器、文件读写和评分。线程环境为 `OPENBLAS_NUM_THREADS=2`、`OMP_NUM_THREADS=4`。P95 是 95% 的图片在该时长内完成的分位数。

| 图组 | 张数 | 两版字符正确率 | 中位数，毫秒，a10 → a11 | P95，毫秒，a10 → a11 |
|---|---:|---:|---:|---:|
| 十字体 A（unseen） | 200 | 95.58% | 152.23 → 68.91 | 226.93 → 95.49 |
| 十字体 B（recheck） | 200 | 95.87% | 143.42 → 64.02 | 222.72 → 93.15 |
| 原十字体（gdi） | 200 | 95.45% | 126.83 → 58.19 | 227.57 → 93.89 |
| 压力组（stress13） | 200 | 95.31% | 105.36 → 47.61 | 152.25 → 71.22 |
| 历史留出（blind13） | 200 | 95.17% | 118.76 → 54.88 | 187.30 → 88.11 |
| 混合字号半尺寸（mixed） | 200 | 96.99% | 105.54 → 56.51 | 203.36 → 95.39 |
| 网页 100% | 48 | 98.25% | 31.19 → 32.61 | 40.00 → 41.57 |
| 网页 75% | 48 | 98.62% | 35.94 → 34.63 | 131.62 → 139.33 |
| 网页 50% | 48 | 97.52% | 59.56 → 59.69 | 89.56 → 87.88 |
| 原灰度组（prior） | 18 | 100.00% | 22.92 → 22.26 | 30.65 → 30.07 |
| 灰度 A（fresh） | 120 | 96.05% | 22.53 → 22.77 | 35.29 → 34.87 |
| 灰度 B（repeat） | 200 | 96.93% | 21.99 → 22.51 | 37.99 → 35.87 |

字符正确率按通用校对前的页面读数计算，NFC、忽略空白、保留大小写与标点。以上是复测，不能用于推断全新样本的正确率。各版均保留未使用多视图复读的原有流程，部分网页和灰度组耗时略有增加。本次测量不代表所有设备的速度。使用 `python benchmarks/windows_speed.py` 可从 CSV 复算汇总数值。

## 改动范围

- 触发 Windows 小字复核时仍保留首读和四种附加视图。两份笔画滤镜可同时计算，保留原始运算与参数。单通道视图一次传入本机进程，在独立的 Windows OCR 实例上并发处理，按固定顺序合并。并发失败时退回串行读图。
- 单张模式固定使用 Windows OCR 时，同项目连续读图会短时复用进程，切换设置、开启批次或空闲约 90 秒后释放。第一张图片仍需启动引擎。原图对照、其他引擎和独立预处理不使用这一单图缓存。
- 多实例会增加瞬时 CPU 与内存占用。不要将某次预热后的耗时用于承诺首次启动速度。

## English notes

The same 1,682 previously tested images ran through both versions, alternating which ran first. All raw readings, previews, corrected passages, first-pass line geometry, review flags and edit counts matched. On the two 200-image 13 px groups, median time dropped from 152.23 to 68.91 ms and from 143.42 to 64.02 ms. Some other groups were slightly slower. Timings cover the warm pipeline and exclude startup, UI, disk access and scoring.

The five views are unchanged. The app overlaps the two filters, sends grayscale views together and collects concurrent Windows OCR results in input order. A serial fallback remains available. Extra concurrent work can increase peak CPU and memory use.
