# 0.23.0a1 · Review priorities and timing / 复核分级和速度

[Setup / 安装自检](../skills/ocr-context-corrector/references/start.md) · [0.22 baseline / 上版基线](routing.md) · [Per-image decisions / 逐图统计](review-500.json)

## Review requests

We replayed the 0.22 readings from 500 English passages at three sizes. This is a development set. The work changed which disagreements need inspection. It did not change any text. The 419,574 reference letters and digits include the same passages rendered three times. Accuracy for Accurate mode remains 99.9731%.

| Policy | 0.22 manual | 0.23 manual | Advisory only | Alphanumeric mismatch in advisories | Strict mismatch in advisories |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fast | 0 | 0 | 0 | 0 | 0 |
| Balanced | 182 | 180 | 2 | 0 | 2 |
| Accurate | 578 | 538 | 40 | 0 | 20 |

The primary reading is retained. A secondary spelling outlier can become an advisory only when a second reading agrees with the primary on case, punctuation and word boundaries after whitespace normalization. Conflicting numbers, identifiers, real-word alternatives, proposed edits and incomplete responses still need inspection. The narrow typography rule covers quotation marks around labels containing underscores. Strict scoring ignores only whitespace. For work sensitive to punctuation, use `--strict-review` to keep the original review threshold. A shared error may still go undetected. This is not an independent benchmark.

在 500 段英文的三档共 1,500 张图上回放 0.22 的读数。新版改变的是哪些分歧需要优先核对，识别文字逐张相同。准确模式仍为 99.9731%。普通提示保留在 advisories，未修改文字。40 张降级图片的英数均与原文相符，其中 20 张按保留标点和大小写的严格口径仍有差异。上述样本参与过开发。金额、标识符和重要内容仍需人工检查。用 `--strict-review` 可以保留原有复核要求。

## Timing

On a Windows machine with an RTX 5070 Ti and a CPU PP-OCRv5 pipeline, 72 synthetic screenshots from the prior test were processed twice, alternating serial and overlapped execution. All readers were already loaded. The same ordered engine calls, output text and review decisions were observed for both runs of each image. The two implementations used the same 0.23 code with overlap disabled or enabled. Speed is not compared across different machines or test sessions.

| Warm Accurate / 准确模式预热后 | Serial / 串行 | Overlap / 并行 |
| --- | ---: | ---: |
| Median per image / 单张中位数 | 664 ms | 536 ms |
| Total for 72 images / 总耗时 | 122.53 s | 114.26 s |
| 95th percentile / 第 95 百分位 | 5.44 s | 5.47 s |

Overlap was faster for 65 of 72 images. The long tail did not improve, and the machine was also under load. For constrained devices use `--serial`. Times exclude startup. Reading more than one PNG per command also avoids reloading models for each file.

实机测试沿用 24 段合成文字、三档共 72 张图。每张图分别串行、并行各跑一次，轮换执行顺序，共 144 次。使用同一版程序，只切换并行开关。65 张更快，但慢请求并未加速。电脑同期还有其他负载，不能承诺其他机器也能达到该速度。两种方式的引擎调用顺序记录、识别文本和复核决定均一致。
