# 0.22.0a1 · Routing and preservation / 路由与原文保护

[Configuration / 用法](../skills/ocr-context-corrector/references/routing.md) · [Paired counts / 同图统计](routing-500.json)

**2026-12-14.** The 500-passage comparison replays the same four engines' saved readings on the original images from [0.21](vision.md). Each scale has 139,858 reference letters and digits. The scoring key is unchanged. Engine calls are the number of full-image readings requested by the policy during replay. Local line retries do not count as additional engines. The fixed English set informed development. It is unsuitable for a blind release test.

原有 500 段英文按原图计算字高，使用 0.21 的四种同图读数重新运行路由和复核。每档 139,858 个英数字符。调用数指策略请求的整图读数，不把局部行重读另算成一个引擎。规则参考了这批数据，不能当作正式发布盲测。

| Profile / 方案 | Edits / 英数错误 | Exact / 英数全对 | Reader calls / 读数 | Flagged / 提示复核 |
| --- | ---: | ---: | ---: | ---: |
| 0.21 GLM-OCR | 116 | 1,426 | 1,500 | — |
| 0.22 Fast | 116 | 1,426 | 1,500 | 0 |
| 0.22 Balanced | 115 | 1,427 | 2,457 | 182 |
| 0.22 Accurate | 113 | 1,429 | 3,527 | 578 |
| 0.21 PaddleOCR-VL | 3,033 | 1,263 | 1,500 | — |
| 0.22 PaddleOCR-VL | 615 | 1,351 | 1,500 | 115 |

The first three policies had GLM-OCR, PP-OCRv5, Qwen3-VL-2B and PaddleOCR-VL-1.8 available. GLM was the first choice in each. A review flag is a request for inspection. It does not imply an error. Of 578 Accurate flags, 511 were already correct under the alphanumeric metric. Of the 32 crops that were correct in 0.20 but wrong under GLM in 0.21, Accurate restored 3 and flagged the other 29. With only the three vision models configured, Balanced proposed no spelling edits.

前三种策略都配置了上述四个引擎，首读均选择 GLM。复核提醒不等于识别错误。准确模式的 578 张提示中，511 张按英数口径已经全对。0.20 原本全对但 0.21 GLM 读错的 32 张中，新版准确模式恢复了 3 张，另 29 张都提示复核。只提供三个视觉模型时，均衡模式未提出拼写替换。

VL cleanup changed 98 images and reduced 3,033 edits to 615. This guarded rule preserves uncertain markup and is narrower than the earlier post-hoc test. The original reading is always retained. No new alphanumeric loss was observed in this replay.

VL 格式清理改变了 98 张图片的预览，英数错误从 3,033 降至 615。为保留不确定的标记，正式实现比之前的事后试算更保守。此次回放中没有一张图因清理而增加英数错误。

## Separate live check · 独立列出的实机小样本

We rendered 24 newly written English paragraphs at three scales (72 images) with four fonts. The material includes dates, amounts, technical identifiers, similar characters and literal commands. We used these synthetic examples for debugging and timing, so they are not an independent validation sample. All three policies produced 33 edits across 9,990 reference characters. The VL formatting test reduced 60 to 21, concentrated in one image. No general improvement can be inferred from that example.

24 段新写英文按三种尺寸渲染，共 72 张合成图，含日期、金额、相近编号、路径和原样保留的命令。它们用于调试与计时，不属于独立盲测。三种策略均为 9,990 个英数字符中有 33 次编辑。VL 清理从 60 次降到 21 次，收益集中在一张图，不能据此推断一般效果。

Warm median times on one Windows machine with a GeForce RTX 5070 Ti were 144 ms for Fast, 258 ms for Balanced and 628 ms for Accurate. The standalone GLM reference took 151 ms. We rotated the execution order over the 72 images and excluded model startup. The small difference between Fast and GLM is timing variation. They used the same underlying reader.

上述 72 张图在一台 RTX 5070 Ti 电脑上轮换运行顺序，不计首次启动。预热后的单张中位耗时分别为 144、258 和 628 毫秒，单独使用 GLM 为 151 毫秒。Fast 和单独 GLM 的底层识别相同，几毫秒的差异不应解释成性能提升。
