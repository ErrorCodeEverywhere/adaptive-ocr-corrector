# 0.38.0a1 · Reading order and symbols / 阅读顺序与符号

[Usage / 用法](../skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting) · [Paired totals / 同图汇总](order38.json)

The largest gain came from reading the last line of the left column before the right column. On the 96 mixed images, 29 improved, 67 tied and none regressed by character distance. The page-level exact count rose from 38 to 60. The score of 99.36% measures characters. It does not mean every page was correct.

主要收益来自跨栏顺序。综合组 96 张图中，29 张字符错误减少，67 张持平。仅忽略空白时，完全正确的图片由 38 张增至 60 张。99.36% 是字符正确率，仍有 36 张图至少有一处差异。

## Three new sets / 三组新页面

Each page was rendered at original size, then resampled to 75% and 50% with Lanczos. The same content appears three times. Each policy had the same two local readers available. The primary score keeps letter case and punctuation, normalizes to NFC, drops whitespace and subtracts total character edit distance divided by total reference length from one. Blank or incomplete answers count. The historical metric keeps ASCII alphanumeric characters after NFKC and case folding.

| Set / 组别 | Images / 图片 | Characters / 字符 | 0.37 | 0.38 first / 首轮 | 0.38 final / 最终 |
|---|---:|---:|---:|---:|---:|
| Mixed / 综合 | 96 | 19,152 | 94.831% | 99.222% | 99.358% |
| Formula development / 公式调整 | 36 | 5,424 | 96.018% | 96.018% | 99.189% |
| Additional tables / 额外表格 | 48 | 6,795 | 99.794% | 99.794% | 99.794% |

The mixed set has 12 two-column layouts, eight ruled tables, four examples with literal punctuation and eight Git manual excerpts. Text came from the authored page or the document DOM. The readers received pixels only. For column order, we compared the first 12 normalized alphanumerics of the left tail and the start of the right column. Missing or repeated anchors count as unknown. The check passed on 15 of 36 images in 0.37 and 36 of 36 in 0.38. This checks one boundary per image. It cannot certify an entire page.

The column rule was fixed before these new images. We used errors from the mixed and formula sets to refine formatting. The final 48 images were first read before the last row-count fix. They showed no gain in either run, with no matching formulas to convert. None of these groups is a large independent estimate of OCR accuracy.

每页按 100%、75%、50% 测三次，三档共享原文。参考答案来自页面排版原文或 Git 手册的网页文字。主指标保留大小写和符号，做 NFC 规范化并去掉空白，再用 1 减去总字符编辑距离与参考字符总数之比。历史英数指标单列。双栏检查只比较左栏末项和右栏起始项的前 12 个规范化英数字符出现位置，缺失或重复则记为未知。通过这项检查不能保证整页无错。

跨栏规则在新图测试前确定。综合组和公式组的错误用于完善格式规则。额外 48 张图首次测试后修正了公式表格末行计数，复测仍为 14 个错误。这批数据不足以推断其他领域的普遍正确率。

## Where the gains came from / 分项结果

| Mixed set / 综合组 | Images | 0.37 edits | 0.38 edits |
|---|---:|---:|---:|
| Columns / 双栏 | 36 | 602 | 13 |
| Ruled grids / 有框表格 | 24 | 340 | 62 |
| Literal examples / 字面符号 | 12 | 31 | 31 |
| Git manual / Git 手册 | 24 | 17 | 17 |

The direct baselines used GLM-OCR and Qwen3-VL-2B separately on original pixels without library enlargement or review. The 0.35 whole-image strategy and the two smart policies use automatic routing. All models were already loaded. The initial comparison rotated the five policies. A second run interleaved both smart policies over the 180 new images. Reported smart timings come from this paired rerun. Model loading and file decoding are excluded. Differences between direct OCR and the two-reader pipeline include preprocessing, routing and additional model calls. The Skill alone was not evaluated.

原图直读分别调用 GLM-OCR 和 Qwen3-VL-2B，不加库内放大和校对。0.35 整图和两个按需版本都使用自动路由。综合组首轮轮换五种配置，最终复测对全部 180 张新图轮换两个按需版本。按需耗时取最终复测，排除启动与文件解码。原图与自动模式的差异包含预处理、路由和额外调用，不能单独归给 Skill。

### Symbols / 符号

On the mixed set, punctuation and symbol sequence edits fell from 413 to 103. For a narrower diagnostic using only `−±×µ°%≤²–+=`, the distances were 40 → 37 over 186 reference characters. In the other groups they were 38 → 26 over 108 and 10 → 10 over 156. These counts compare filtered sequences. They omit other symbols and do not check that a unit belongs to the right value. Verify dashes, signs, exponents and units visually.

综合组里单独抽取标点和符号，编辑距离由 413 降至 103，主要减少了多余的表格标记。只看上面列出的 11 个技术字符，综合组 40→37，公式组 38→26，额外表格 10→10。这项诊断无法判断单位是否和对应数字匹配。范围线、负号、微符号和希腊字母仍可能混淆。

### Earlier pages / 旧页回归

All 228 prior images reproduced their recorded 0.37 text. The earlier 48-image set now has zero reversed anchors, down from seven. Across the original 99 images the symbol-inclusive score rose from 95.746% to 98.286%, still slightly below 0.36 full segmentation at 98.414%. The fixed-reader comparison in the previous section of the benchmark history belongs to 0.37. We did not repeat those six readers here.

旧 228 张图逐张复现了 0.37 存档。原 48 张留出图中的 7 处逆序均恢复。最早 99 张回归图含符号正确率从 95.746% 提至 98.286%，仍略低于 0.36 完整分区的 98.414%。六引擎固定路由沿用旧版历史数据，本次未复测。
