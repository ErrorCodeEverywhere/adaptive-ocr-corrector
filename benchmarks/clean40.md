# 0.40 · Table text and review / 表格文字与复核

[Usage / 用法](../skills/ocr-context-corrector/references/mixed-page.md#table-text-and-review) · [Counts / 汇总](clean40.json) · [0.39 protocol / 上轮方案](validation39.md)

**The improvement comes from formatting.** The 0.39 and 0.40 readers made the same calls and returned identical raw text on all 162 new inputs. Twelve table images improved when 0.40 converted an HTML table to tab-separated text. The other 150 readings kept the same character distance. No new value was inferred. Check column alignment against the image before using a number.

**这轮提升来自表格格式转换。** 162 张新图中，两版引擎读数相同。12 张因去除多余的 HTML 表格标记而改善，其余 150 张字符距离持平。模型本身的识别能力没有因这次更新发生变化。

## Fresh paired reads / 新图实测

We froze the default rules before measuring 54 new regions. Fifteen paragraphs each came from the [R manual](https://cran.r-project.org/doc/manuals/r-release/R-intro.html) and [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html). Eighteen tables use 54 previously unused rows from [NIST CODATA](https://physics.nist.gov/cuu/Constants/Table/allascii.txt), with varied fonts, rules and spanning headers. Six authored examples show literal table code. The materials share source families with the previous study. This is a check on new content, not an independent domain test.

新组有 30 个网页正文片段、18 张重新排版的物理常数表、6 张需要保留 HTML 源码的图片。每个区域按原尺寸、75%、50% 测试。三种尺寸来自同一份内容，共 36,906 个计分字符。参考答案取自网页与排版原文。该组含有新内容，与旧组共享来源和部分版式。

| Set / 新组 | Images | 0.39 edits | 0.40 edits | 0.39 exact | 0.40 exact |
|---|---:|---:|---:|---:|---:|
| Prose / 正文 | 90 | 42 | 42 | 71 | 71 |
| Tables / 表格 | 54 | 2,651 | 17 | 41 | 46 |
| Literal markup / 代码 | 18 | 22 | 22 | 17 | 17 |
| All / 合计 | 162 | 2,715 | 81 | 129 | 134 |

The primary score keeps case and symbols. After NFC normalization it removes whitespace and subtracts the total character edit distance divided by the reference length from one. Tabs and empty cells require additional checks. Among 54 table inputs, 48 output digit sequences matched the reference exactly. This ignores signs, decimals and cell positions. Of the 12 conversions, 11 were at half size and one at 75%. Neither version changed the raw reader text to resolve uncertain glyphs.

主指标保留大小写和符号，按 NFC 规范化后去除空白，再用 1 减去总编辑距离与参考字符总数的比值。12 张改善的图片中有 11 张是半尺寸，另 1 张是 75%。54 张表格中有 48 张数字序列全对，仍需核对正负号、小数点和列位置。主指标不衡量制表符或空格是否准确。

**Why one chart label has an asterisk** Direct Qwen3-VL-2B produced long, sometimes repetitive answers at half size. Of 54 images, 13 hit the output limit and eight triggered the repetition warning. These groups can overlap. The edit rate was 152.05%, so 1 − CER was −52.05%. The chart alone uses a zero floor for this point. The aggregate still includes every insertion and all 54 images.

**图中星号的含义**　Qwen 直接读取半尺寸图片时，54 张里有 13 张达到输出上限，8 张触发重复输出告警，两者有重合。多余文字也计错，因此编辑错误率可超过 100%。这一格的原始 1 − CER 为 −52.05%，图示下限为 0%。汇总保留全部插入和失败记录。

## Review trade-off / 复核取舍

| New prose only / 仅新正文 | Flagged / 提示 | Exact but flagged / 全对仍提示 | Wrong without a flag / 漏报 |
|---|---:|---:|---:|
| 0.39 | 90 | 71 | 0 |
| 0.40 smart | 34 | 26 | 11 |
| 0.40 strict review | 90 | 71 | 0 |

The 11 newly unflagged prose discrepancies did not change the normalized ASCII letters or digits. Case, punctuation and other symbols can still matter. Use `--page --smart --strict-review` for verbatim work. Strict mode was verified by replaying the same calls. It changes the review decision only. No strict-mode latency was measured. Some correct tables are intentionally flagged to check the conversion.

默认模式少了 45 张全文正确却提示复核的正文，同时漏掉了 11 张存在差异的正文。按旧的英数口径，这 11 张仍然全对。逐字转录建议加 `--strict-review`。严格模式使用同一批模型调用回放验证，未单独计时。表格转换成功后也会提醒核对，因此“全对仍提示”并不意味着每条提醒都多余。

## Timing and replay / 速度与旧组回放

All five configurations ran once per image in rotating order after model warm-up. No calls were shared in the new runs. Times exclude startup and file decoding. On 162 images, the 0.39 and 0.40 smart paths took 48.07 and 47.68 seconds respectively. The difference is small enough that another run could reverse it. Raw GLM-OCR took 34.06 seconds, Qwen3-VL-2B took 74.30 seconds and GLM-OCR with 2× enlargement and a 32-pixel white border took 42.16 seconds.

The 1,500 earlier images informed development. Replaying the recorded calls, we verified crop pixels, engine choice, call order, region boxes and original readings. The score rose from 94.428% to 99.358%. All 90 HTML conversions occurred on the 300 table images. Table accuracy changed from 67.186% to 99.722%. Whole-image exact matches increased from 883 to 913. These figures describe a regression test.

新图对五种配置轮换实测，模型预热后不复用读数，排除启动和文件解码。两版总耗时相差 0.39 秒，无法据此断定提速。旧组 1,500 张图用于开发，仅回放，沿用 0.39 的原始读数并逐一检查调用顺序、区域坐标、模型与像素。旧表格 90 张转换成功，整组严格全对数由 883 增至 913。

Old prose flags fell from 899 to 416 of 900. This removed 389 flags on exact prose images and 94 flags on images with errors. Four of those 94 also differed under the letters-and-digits metric. The older two-column set still has 290 images with unflagged discrepancies, including punctuation. The stricter option restores single-region alerts and cannot guarantee detection on split pages.

旧正文 900 张中，提示从 899 张降至 416 张，减少了 389 个全对提醒，同时少提示了 94 张有差异的图片。其中 4 张存在英数字符差异。旧双栏仍有 290 张存在差异却没有触发提醒。严格模式能恢复单区域提示，不能保证多区域逐字无误。
