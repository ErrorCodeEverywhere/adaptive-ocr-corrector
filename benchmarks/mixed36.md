# 0.36.0a1 · Reading mixed pages in regions

The optional [page mode](../skills/ocr-context-corrector/references/mixed-page.md) detects blocks from whitespace and visible ink. It sends each crop through adaptive routing and joins the readings in the estimated order. Ordinary single-crop behavior is unchanged.

## Same image, two paths

We compared the 0.35 single-crop strategy with the 0.36 page strategy. Both had local GLM-OCR and Qwen3-VL-2B available. Each path received the entire image and no layout labels. The 99 inputs combine 24 authored examples and nine SQLite documentation excerpts at 100%, 75% and 50%. The three sizes share content. The authored examples reuse eight text themes across different layouts. This is a development benchmark.

| Layout | Images | Whole errors | Split errors | Better | Worse |
|---|---:|---:|---:|---:|---:|
| Stacked blocks | 24 | 0 | 0 | 0 | 0 |
| Two columns | 24 | 46 | 0 | 7 | 0 |
| Borderless rows | 24 | 0 | 0 | 0 | 0 |
| SQLite excerpts | 27 | 0 | 21 | 0 | 2 |
| Combined | 99 | 46 | 21 | 7 | 2 |

Alphanumeric accuracy went from 99.810% to 99.913% across 24,231 letters and digits. All seven improvements were on two-column images. Both regressions were on original-size SQLite excerpts. One repeated a short answer in a dense table. The other interleaved a wrapped column with a neighboring column. Both requested review. Across the 27 real excerpts, accuracy fell from 100% to 99.750%.

| Size | Whole | Split | Better / worse |
|---|---:|---:|---:|
| 100% | 99.950% | 99.740% | 1 / 2 |
| 75% | 99.876% | 100.000% | 2 / 0 |
| 50% | 99.604% | 100.000% | 4 / 0 |

The score uses one minus pooled character edit distance divided by reference length after NFKC normalization, case folding and filtering to ASCII letters and digits. A perfect score can hide a wrong minus sign or unit. A separate check retained punctuation and case while removing whitespace. It rose from 94.000% to 98.414%, in part because splitting reduced formatting markup. For the 72 authored pages we also checked whether the exact measurement appeared with its internal spacing. That count **fell from 63 to 60**. The three losses were spaces between a number and its unit.

## Time and coverage

Both models were preloaded. Each image was read once per path, alternating which path ran first. On this machine the 99 images took 46.03 seconds as whole crops and 67.26 seconds with segmentation, including local checks and retries. These totals exclude file decoding and model startup. Model calls rose from 104 to 1,009. The 466 regions included 343 text or label paths, 71 value checks and 52 table paths. A region count is not an estimate of segmentation accuracy.

The six fixed-reader controls used the same inputs. Qwen had the highest segmented alphanumeric score at 99.938%, six fewer edits than the two-reader router. The fixed GLM-OCR whole-image path had two length-limited calls and PaddleOCR-VL had one. These outputs remain in the scores. One large GLM request exceeded the initial context capacity of the parallel runner. It was rerun at the main test capacity. Controls were processed separately and are not used for latency comparisons.

The previous six-reader table and numeric benchmarks used individual row or field crops. Their scores do not measure full pages. All images, reference text and per-call traces remain local. The [aggregate counts](mixed36.json) contain no source images or raw OCR text.

## 中文说明

0.36 适合尝试双栏和有明显间隔的混合页面。99 张图来自 33 个输入，三种尺寸复用相同内容。自制组用于开发，实际页面取自 SQLite 文档中的段落和相邻表格。参照文字来自页面节点及表格单元格，程序只接收图像。

主指标忽略符号、大小写和空白。双栏有 7 张改善，另外两张真实文档退步。原尺寸组英数正确率下降，75% 和 50% 组提高。数值完整出现的次数因空格丢失从 63 降到 60。建议默认保留单区域模式，遇到明显双栏、内容混排或阅读顺序异常时再尝试分区，逐块核对。
