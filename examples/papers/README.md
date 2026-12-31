# OCR examples and feedback evaluation

[Development labels and original builds · 新旧编号对照](../../VERSIONING.md)

[中文说明](#中文说明) · [Feedback replay](#feedback-replay) · [多轮回放](#多轮回放) · [Project README](../../README.md) · [中文主页](../../README.zh-CN.md)

What happens when OCR reads `cell size` as `cen size`? Try the saved tokens to see how a nearby word changes the suggestion. To test image recognition separately, run the Windows reader on the six PNGs below.

## Replay the saved tokens

From the repository root, run **one** of these commands. The first uses the installed CLI. The second runs the standalone skill script. Neither requires an OCR engine or writes feedback. Use a fresh database path to keep previous feedback out of the results.

```sh
adaptive-ocr examples/papers/paper-terms.json --project papers --db local/paper-demo.sqlite3
python skills/ocr-context-corrector/scripts/context.py examples/papers/paper-terms.json --project papers --db local/paper-demo.sqlite3
```

The [input file](paper-terms.json) includes four observations and one control. The control repeats `cen` without a cue.

| Observed token | Nearby words | Proposed text | Status |
| --- | --- | --- | --- |
| `forest` | `Hawaiian birds` | `forest` | `review` |
| `valuaNe` | `tree species` | `valuable` | `suggestion` |
| `incresed` | `cell elasticity.` | `increased` | `suggestion` |
| `cen` | `size.` | `cell` | `suggestion` |
| `cen` | *(none)* | `cen` | `review` |

Both `review` rows preserve the original text for different reasons. The example vocabulary has no entry for `forest`. It lists `cen` as a variant of `cell`, but the last row lacks a cue such as `size`.

## Read the images on Windows

The [optional adapter](read-windows.ps1) requires Windows PowerShell 5.1 and the English (US) OCR language pack. Run it from the repository root.

```powershell
.\examples\papers\read-windows.ps1
```

It enlarges each image by a factor of two using bicubic interpolation, adds a 32-pixel white margin on every side and passes the result to Windows OCR. It prints raw readings as JSON. This step uses no network connection or Python package. Your readings may vary by OCR version.

## Images and sources

Each crop shows two lines of body text on page 2 of a PLOS ONE article. Page 1 of each PDF identifies the work as CC0. The images omit author details, affiliations, branding, tables and illustrations.

### Forest birds

![Text on forest birds and climate change](birds-144.png)

[72 DPI crop](birds-72.png) · [Fortini et al., 2015, PLOS ONE, e0140389](https://doi.org/10.1371/journal.pone.0140389) · Page 2, box `(196, 301, 580, 329)`.

### Forest management

![Text on the effects of climate change on forests](forest-144.png)

[72 DPI crop](forest-72.png) · [Hashida et al., 2020, PLOS ONE, e0230525](https://doi.org/10.1371/journal.pone.0230525) · Page 2, box `(196, 106, 580, 133)`.

### Water and plant growth

![Text on water availability and changes in cell size](water-144.png)

[72 DPI crop](water-72.png) · [Delfin et al., 2021, PLOS ONE, e0256342](https://doi.org/10.1371/journal.pone.0256342) · Page 2, box `(196, 282, 580, 309)`.

PDFium rendered each region at 144 and 72 DPI. The coordinates are PDF points from the top left, in the order `(left, top, right, bottom)`. The printed text is unchanged. The excerpts retain their [CC0 1.0 dedication](https://creativecommons.org/publicdomain/zero/1.0/). The project’s original code uses [MITNC-1.0](../../LICENSE).

## Three-paper example results

The five rows above illustrate individual decisions. The measurements below cover **all 72 reference words** in the three excerpts. Each resolution shows the same passages.

| Input | Raw OCR edits | Default vocabulary | Three configured variants |
| --- | ---: | ---: | ---: |
| 72 DPI | 13 | 13 | 10 |
| 144 DPI | 0 | 0 | 0 |

We split text on whitespace, ignored case and outer punctuation, and counted word insertions, deletions and substitutions. Each token had up to two neighboring words on either side as context.

We configured the variants after checking these images. The results show what those rules fixed on these examples. They cannot predict accuracy on new papers. The helper did not restore words omitted by OCR.

## Adaptive ranking

We froze the scoring code before evaluating eight additional CC0 papers. These papers contributed 480 two-line regions and 13,498 reference words. The published article identifiers below are separate from the previous test sets. The twelve development papers supplied the same vocabulary, nearby cues and simulated confirmations to both versions. Each checkpoint scores the same OCR readings.

[0142426](https://doi.org/10.1371/journal.pone.0142426) · [0168831](https://doi.org/10.1371/journal.pone.0168831) · [0176313](https://doi.org/10.1371/journal.pone.0176313) · [0183431](https://doi.org/10.1371/journal.pone.0183431) · [0201951](https://doi.org/10.1371/journal.pone.0201951) · [0228980](https://doi.org/10.1371/journal.pone.0228980) · [0232052](https://doi.org/10.1371/journal.pone.0232052) · [0266871](https://doi.org/10.1371/journal.pone.0266871)

### Remaining word edits at 72 DPI

| Rounds | Labels | 0.7.0 default | 0.7.0 with E5 | 0.8.0 default |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0 | 2,871 | 2,871 | 2,871 |
| 1 | 73 | 2,862 | 2,850 | 2,824 |
| 3 | 198 | 2,827 | 2,811 | 2,760 |
| 6 | 357 | 2,783 | 2,767 | 2,706 |
| 9 | 516 | 2,739 | 2,726 | 2,664 |
| 12 | 784 | 2,716 | 2,701 | 2,650 |

This comparison assumes that every word suggestion is accepted. At round twelve, the raw OCR needed 2,871 edits. The earliest reproducible catalog helper (0.1.0) needed 2,870. Version 0.8.0 saved 221 edits relative to raw OCR, 220 relative to 0.1.0 and 66 relative to the default 0.7.0 engine. Of those 66 improvements, 34 used an error and target pairing absent from the previous feedback. At 144 DPI, all four field configurations and the raw OCR required 142 edits.

A more aggressive control accepted the sole candidate remaining after the earlier eligibility checks. It saved 73 edits over 0.7.0 without vectors, seven more than the scored rule. The new rule intentionally leaves some cases unresolved. This result does not demonstrate that scoring outperforms the aggressive control.

### Review before accepting

Default passage mode left 2,735 edits in both versions at 72 DPI. Including low-confidence suggestions reduced the count to 2,706 with 0.7.0 and 2,638 with 0.8.0, both without vectors. At 144 DPI both passage modes needed 140 edits. Passage mode used the same 1,580 training phrases at round twelve. A new low-confidence suggestion does not change default passage text.

No added suggestion increased the measured edit count on these eight papers. A separate hand-written counterexample, “A sudden urge to leave”, elicited an incorrect suggestion of `large` for `urge`. The default passage result kept the original. The score measures evidence for review. It is not a correctness probability.

The fixed eight-paper regression set used during development is different. On that set, 0.8.0 saved 71 edits over the 0.7.0 default, while the aggressive control saved 79 with two neutral replacements. Do not add those results to the independent test.

## Semantic comparison

We selected eight additional English papers after development. They contributed 469 two-line regions and 13,139 reference words. The OCR readings, training data, spelling candidates and scoring were identical for each paired comparison. The baseline is the released 0.6.0 field matcher. We checked that 0.7.0 with the model disabled reproduced its field outputs at every checkpoint. We used the same twelve development papers in the order listed below. No article from the eight-paper test set supplied training labels.

[0163906](https://doi.org/10.1371/journal.pone.0163906) · [0195115](https://doi.org/10.1371/journal.pone.0195115) · [0209619](https://doi.org/10.1371/journal.pone.0209619) · [0239184](https://doi.org/10.1371/journal.pone.0239184) · [0255298](https://doi.org/10.1371/journal.pone.0255298) · [0258060](https://doi.org/10.1371/journal.pone.0258060) · [0274808](https://doi.org/10.1371/journal.pone.0274808) · [0313880](https://doi.org/10.1371/journal.pone.0313880)

### What changed with embeddings?

We scored all field suggestions as accepted, including low-confidence ones. Word error rate is total word edits divided by reference words. Lower is better. The 72 DPI counts below are separate checkpoints on the same examples.

| Rounds | Simulated confirmations | Edits without vectors | Edits with vectors | Net reduction |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0 | 2,732 | 2,732 | 0 |
| 3 | 198 | 2,684 | 2,674 | 10 |
| 6 | 357 | 2,647 | 2,636 | 11 |
| 9 | 516 | 2,610 | 2,592 | 18 |
| 12 | 784 | 2,582 | 2,567 | 15 |

At round 12 the 72 DPI raw readings needed 2,732 edits. The existing rules brought that to 2,582. Enabling the model reduced it by another 15, from 19.65% to 19.54% word error rate. Six papers improved and two stayed unchanged. Of the 15 changes, 12 had appeared as spelling pairs in earlier feedback. None increased the measured edit count. At 144 DPI, the raw count was 119 and both modes required 120 edits. The vector stage made no change there.

### Does the meaning explain the difference?

We kept ordinary decisions and spelling candidates fixed and permuted the context presented to the vector stage among the 83 eligible low-resolution cases. Across 100 permutations the mean reduction was 13.11 edits. In 34 permutations the shuffled context did at least as well as the real context. Accepting a single eligible candidate without an embedding test saved 79 edits in this set, with two neutral edits. That aggressive control can change valid words and is not an automatic correction policy.

The paired gain is real for these inputs, but the evidence for a distinct semantic advantage is weak. The experiment cannot establish a general accuracy gain. The adapter stays optional and its suggestions require review. The word counts above do not describe automatic changes under the default passage threshold.

A separate hand-written diagnostic used ten misspellings with two declared alternatives each and four contexts per spelling. The rule-only matcher deferred all 40 cases. With embeddings, 14 of 20 English contexts and 3 of 20 Chinese contexts selected the intended word. The remaining 23 were deferred. All ten unrelated controls were deferred as well. These are synthetic examples, outside the paper results.

## Passage evaluation

We froze the 0.6.0 code and tested three additional CC0 articles with 180 two-line regions and 5,159 reference words. We excluded one older article before OCR because its page layout was incompatible with the extraction protocol. The earlier papers were available for development. Only the original twelve training papers provided terms, feedback and phrase counts.

**New test articles** · [0128182](https://doi.org/10.1371/journal.pone.0128182) · [0144089](https://doi.org/10.1371/journal.pone.0144089) · [0240097](https://doi.org/10.1371/journal.pone.0240097)

We compared both releases using identical normalized OCR input, project vocabulary and simulated feedback. Passage mode additionally used two-word English phrases observed at least twice in eligible training text, reaching 1,580 phrases after 12 rounds. The table counts remaining word edits at 72 DPI. Lower is better.

| Rounds | Labels | 0.5.1 fields | 0.6.0 fields | 0.6.0 passage, default | 0.6.0 passage, all |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 1,237 | 1,237 | 1,237 | 1,237 |
| 1 | 73 | 1,217 | 1,216 | 1,225 | 1,216 |
| 3 | 198 | 1,198 | 1,197 | 1,202 | 1,196 |
| 6 | 357 | 1,180 | 1,177 | 1,188 | 1,177 |
| 9 | 516 | 1,160 | 1,158 | 1,173 | 1,158 |
| 12 | 784 | 1,148 | 1,145 | 1,168 | 1,145 |

At round 12, field mode gained three edits over 0.5.1. Passage mode deferred 23 low evidence suggestions by default. Accepting all suggestions saved 92 word edits in 91 changes. One missing space can cost two edits. Without the phrase list, the all-suggestions count was 1,146. At 144 DPI all modes retained 75 word edits.

The test joined normalized input tokens with single spaces to keep the baseline consistent. It tests fused words, not the recovery of original page layout or line breaks. Separate regression tests exercise original offsets, hyphenated wraps, protection and cue aliases. The tiers are heuristics. A lower error count here does not imply every weak suggestion is safe or that accuracy will rise every month.

## Feedback replay

The three examples above illustrate hand-written vocabulary rules. We tested transfer separately by freezing the 0.5.0 matcher before scoring six additional papers. No vocabulary or labels from these six papers entered the learning database.

### Results on six additional papers

The same 350 two-line crops contained 9,757 reference words at each resolution. We held the OCR readings fixed, added one development paper per round in the order listed below, and accepted every suggestion for scoring. The last two columns count **word edits remaining at 72 DPI**. Lower is better.

| Rounds | Project terms | Simulated labels | 0.4.0 | 0.5.0 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 1,909 | 1,909 |
| 1 | 365 | 73 | 1,909 | 1,900 |
| 3 | 865 | 198 | 1,908 | 1,867 |
| 6 | 1,459 | 357 | 1,907 | 1,836 |
| 9 | 2,000 | 516 | 1,907 | 1,813 |
| 12 | 2,524 | 784 | 1,906 | 1,803 |

In round 12, version 0.5.0 reduced word error rate from 19.57% to 18.48%, a decrease of 1.09 percentage points. Version 0.4.0 reached 19.53%. Of the 106 edits saved by 0.5.0, 56 repeated a known correction and 50 involved a new pairing of OCR spelling and target. In 34 of those 50 cases the target itself had never been a feedback label. All 106 targets were present in the project vocabulary.

### Vocabulary and feedback

| Input | Raw edits | Vocabulary only | Feedback only | Both, 0.5.0 |
| --- | ---: | ---: | ---: | ---: |
| 72 DPI | 1,909 | 1,909 | 1,888 | 1,803 |
| 144 DPI | 158 | 158 | 158 | 158 |

The combination helped more than either input alone. At 144 DPI neither version reduced the error count. Across the six papers at round 12, no proposed change increased the edit count. The test is too small to guarantee safe automatic acceptance.

### How the test worked

1. Starting on page 3, we selected up to 60 nonoverlapping two-line passages per paper using text layout and length filters. This excluded the three examples on page 2. We rendered each crop at 72 and 144 DPI, enlarged it twofold and added the white border described above. Windows English (US) OCR read each image once.
2. In the twelve development papers we kept training passages only when normalized 144 DPI OCR matched the PDF text. We collected project terms and neighboring cues, then aligned the 72 DPI output to the reference. English substitutions of one or two character edits with a usable cue served as simulated feedback. The test generated these labels from the reference without individual human confirmation.
3. Context covered up to two words on either side of a token. We excluded common function words from training cues. We compared each passage to the PDF text layer after Unicode NFKC normalization, case folding, whitespace splitting and trimming common punctuation. Word error rate is the total number of insertions, deletions and substitutions divided by the number of reference words.

This offline test measures accumulated feedback in one order, with one OCR engine and similar layouts from a single journal. It cannot predict the effect of using the software for months. PDF text extraction can introduce spacing errors. Check any proposed change before accepting it.

### Development comparison

On the original twelve papers we also rotated four groups of three. Each group was scored after learning from the other nine papers. Each checkpoint covers 706 crops and 20,607 reference words. These papers informed development, so the six-paper results above are the better test of transfer.

| Input | Raw edits | 0.4.0 after 9 rounds | 0.5.0 after 9 rounds |
| --- | ---: | ---: | ---: |
| 72 DPI | 4,818 | 4,803 | 4,633 |
| 144 DPI | 336 | 337 | 336 |

At 72 DPI, 185 suggestions reduced the edit count and two changes left it unchanged. The eighth round saved 186 edits and the ninth saved 185. More feedback does not always improve the result. At 144 DPI, the earlier `then` → `them` error no longer occurred.

### Paper groups

Development papers in training order, grouped for the four comparisons above. Each link leads to a CC0 paper through its DOI.

1. [0140389](https://doi.org/10.1371/journal.pone.0140389) · [0147317](https://doi.org/10.1371/journal.pone.0147317) · [0198382](https://doi.org/10.1371/journal.pone.0198382)
2. [0202869](https://doi.org/10.1371/journal.pone.0202869) · [0213155](https://doi.org/10.1371/journal.pone.0213155) · [0230525](https://doi.org/10.1371/journal.pone.0230525)
3. [0256342](https://doi.org/10.1371/journal.pone.0256342) · [0272360](https://doi.org/10.1371/journal.pone.0272360) · [0281927](https://doi.org/10.1371/journal.pone.0281927)
4. [0306267](https://doi.org/10.1371/journal.pone.0306267) · [0315531](https://doi.org/10.1371/journal.pone.0315531) · [0326562](https://doi.org/10.1371/journal.pone.0326562)

Six additional test papers, kept separate from development.

[0168880](https://doi.org/10.1371/journal.pone.0168880) · [0249715](https://doi.org/10.1371/journal.pone.0249715) · [0280322](https://doi.org/10.1371/journal.pone.0280322) · [0294829](https://doi.org/10.1371/journal.pone.0294829) · [0317146](https://doi.org/10.1371/journal.pone.0317146) · [0320380](https://doi.org/10.1371/journal.pone.0320380)

---

## 中文说明

当 OCR 把 `cell size` 读成 `cen size` 时，相邻的 `size` 会怎样影响纠错建议？可以先用已保存的读数测试纠错逻辑，也可以在 Windows 上重新识别六张截图。

### 重放已保存的读数

在仓库根目录**任选一条**命令运行。第一条使用已安装的命令行工具，第二条运行技能自带的脚本。两者都不需要 OCR 引擎，也不会写入反馈。建议指定新的数据库路径，避免历史记录影响结果。

```sh
adaptive-ocr examples/papers/paper-terms.json --project papers --db local/paper-demo.sqlite3
python skills/ocr-context-corrector/scripts/context.py examples/papers/paper-terms.json --project papers --db local/paper-demo.sqlite3
```

[输入文件](paper-terms.json)包含四条实际读数和一条对照。对照项去掉了 `cen` 的上下文。

| 原始读数 | 相邻词汇 | 建议文字 | 返回状态 |
| --- | --- | --- | --- |
| `forest` | `Hawaiian birds` | `forest` | `review` |
| `valuaNe` | `tree species` | `valuable` | `suggestion` |
| `incresed` | `cell elasticity.` | `increased` | `suggestion` |
| `cen` | `size.` | `cell` | `suggestion` |
| `cen` | *(无上下文)* | `cen` | `review` |

两条 `review` 都保留了原文，但原因不同。示例词库没有收录 `forest`。虽然词库记录了 `cell` 可能被读成 `cen`，最后一行却缺少 `size` 这样的线索。

### 在 Windows 上重新识别图片

可选的[图片识别脚本](read-windows.ps1)需要 Windows PowerShell 5.1 和英语（美国）OCR 语言包。请在仓库根目录运行以下命令。

```powershell
.\examples\papers\read-windows.ps1
```

脚本用双三次插值将每张图放大两倍，在四周各加 32 像素白边，再调用 Windows OCR，输出 JSON 格式的原始读数。这一步无须联网或安装 Python 包。不同版本的 OCR 可能产生不同读数。

### 论文来源与截图参数

每篇论文取第 2 页的两行正文，避开作者、机构、期刊标志、表格和插图。PDFium 将同一区域分别渲染为 144 和 72 DPI，保留原文。下表的坐标从页面左上角量起，单位为 PDF 点，顺序为左、上、右、下。

| 论文 | 截图 | 第 2 页裁剪坐标 |
| --- | --- | --- |
| [森林鸟类，Fortini 等，2015](https://doi.org/10.1371/journal.pone.0140389) | [144 DPI](birds-144.png) · [72 DPI](birds-72.png) | `(196, 301, 580, 329)` |
| [森林管理，Hashida 等，2020](https://doi.org/10.1371/journal.pone.0230525) | [144 DPI](forest-144.png) · [72 DPI](forest-72.png) | `(196, 106, 580, 133)` |
| [植物水分，Delfin 等，2021](https://doi.org/10.1371/journal.pone.0256342) | [144 DPI](water-144.png) · [72 DPI](water-72.png) | `(196, 282, 580, 309)` |

三篇论文的首页均有 [CC0 1.0 声明](https://creativecommons.org/publicdomain/zero/1.0/)，节选沿用该声明。本项目的原创代码采用 [MITNC-1.0](../../LICENSE)。

### 三篇论文的示例结果

前面的五行表格只展示单个词的判断。下表统计三段正文的**全部 72 个参考词**。两个分辨率对应同一批文字。

| 输入 | 原始 OCR 编辑次数 | 默认词库 | 配置三条误读规则后 |
| --- | ---: | ---: | ---: |
| 72 DPI | 13 | 13 | 10 |
| 144 DPI | 0 | 0 | 0 |

按空白分词，忽略大小写和词首尾的常规标点，统计词的插入、删除和替换次数。每个词的上下文取左右各最多两个词。

三条规则是在核对这批图片后配置的。结果只说明它们在这些样例上修正了哪些误读，无法据此预测新论文的准确率。OCR 漏掉的词仍然缺失。

### 自适应评分对照

我们先固定评分代码，再在另外八篇 CC0 论文上测试，共 480 段双行正文、13,498 个参考词。[新论文来源](#adaptive-ranking)与前面的开发和测试样本没有重叠。两版使用最初十二篇开发论文提供的同一套词库、邻近线索和模拟反馈，每个阶段都对固定的 OCR 读数评分。

#### 72 DPI 剩余词级编辑次数

| 完成轮数 | 反馈条数 | 0.7.0 默认 | 0.7.0 开启 E5 | 0.8.0 默认 |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0 | 2,871 | 2,871 | 2,871 |
| 1 | 73 | 2,862 | 2,850 | 2,824 |
| 3 | 198 | 2,827 | 2,811 | 2,760 |
| 6 | 357 | 2,783 | 2,767 | 2,706 |
| 9 | 516 | 2,739 | 2,726 | 2,664 |
| 12 | 784 | 2,716 | 2,701 | 2,650 |

表格假设采纳所有逐词建议。原始 OCR 需要 2,871 次编辑，最早可复测的 0.1.0 目录工具需要 2,870 次。第十二轮后，0.8.0 比原始读数少 221 次，比 0.1.0 少 220 次，比 0.7.0 默认版少 66 次。新增的 66 次改善中，有 34 次对应的错词和目标词组合从未出现在反馈里。144 DPI 下，原始读数和各版逐词结果均需 142 次编辑。

另一个更激进的对照直接采纳经过旧版筛选后剩下的唯一候选。它比 0.7.0 默认版少 73 次编辑，比新版评分方案多减少 7 次。评分方案主动放弃了一部分候选。这组结果不能证明它优于直接采纳的方案。

#### 逐词建议与整段输出

72 DPI 下两版默认整段输出均需 2,735 次编辑。关闭向量并包含低档建议后，0.7.0 需 2,706 次，0.8.0 需 2,638 次。144 DPI 下两版整段结果均为 140 次。整段模式在第十二轮使用相同的 1,580 条训练短语。默认门槛下，低档建议只列出供复核，不自动改写正文。

八篇新论文中没有观察到新增建议使编辑次数上升。不过，在另写的反例 “A sudden urge to leave” 中，程序错误地建议把 `urge` 改为 `large`。默认整段模式保留了原文。分数反映支持建议的证据强弱，不能当作正确概率。

另有一批参与开发的八篇固定回归论文。在那批数据上，0.8.0 比 0.7.0 默认版少 71 次编辑，直接采纳唯一候选少 79 次，另有两次替换未改善分数。两批结果不能相加。

### 语义向量对照

从另外八篇英文论文中选取 469 段双行正文，共 13,139 个参考词。[论文清单](#semantic-comparison)列出了八篇来源。两组共用相同的 OCR 读数、训练数据、字形候选和判分方法。学习只采用之前的十二篇开发论文。逐轮核对确认，0.7.0 关闭向量时的逐词输出与 0.6.0 一致。

下表统计 72 DPI 输入的剩余词级编辑次数。每一行都是同一批测试文本在不同阶段的结果。为测量候选效果，评分时假设采纳所有逐词建议，包括低档建议。

| 轮数 | 模拟确认 | 关闭向量 | 开启向量 | 净减少 |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0 | 2,732 | 2,732 | 0 |
| 3 | 198 | 2,684 | 2,674 | 10 |
| 6 | 357 | 2,647 | 2,636 | 11 |
| 9 | 516 | 2,610 | 2,592 | 18 |
| 12 | 784 | 2,582 | 2,567 | 15 |

第 12 轮，原始 OCR 需要 2,732 次编辑。原有规则将它降到 2,582 次，向量再减少 15 次，词错误率从 19.65% 降至 19.54%。六篇略有改善，两篇不变。15 处修改中，12 处对应的错词与目标词组合在反馈中出现过。没有观察到向量建议使编辑次数增加。144 DPI 原始读数需要 119 次编辑，两版均需 120 次，向量没有改善这项结果。

#### 改善是否来自语义

我们固定其他条件，只在 83 个符合向量检查条件的低清读数之间打乱向量步骤看到的上下文。100 次打乱后，平均仍能少 13.11 次编辑，其中 34 次与原上下文一样好或更好。另一个对照直接采纳唯一符合条件的候选，净减少 79 次编辑，另有两次修改没有改善分数。这种做法可能误改合法词，未设为默认策略。

这批样本能说明开启向量后分数略有变化，仍无法将全部收益归因于语义理解。向量功能默认关闭，提出的建议需要复核。上表也不代表整段模式在默认门槛下会自动应用的改动。

另做了一个手写的歧义词小测试。十个错词各有两个预先指定的候选，每个错词有四种上下文。原版将 40 项全部留待复核。开启向量后，20 条英文线索有 14 条选对，20 条中文线索有 3 条选对，其余 23 条留待复核。额外的十条无关线索都没有触发替换。手写案例没有计入论文成绩。

### 整段校对评估

固定 0.6.0 版代码后，另选三篇 CC0 论文中的 180 段双行正文，共 5,159 个参考词。另有一篇较早的论文因版式与裁剪流程不符，在识别前排除。之前的样本已用于调试。学习词汇、反馈和短语只来自最初的十二篇开发论文。

**新测试论文** · [0128182](https://doi.org/10.1371/journal.pone.0128182) · [0144089](https://doi.org/10.1371/journal.pone.0144089) · [0240097](https://doi.org/10.1371/journal.pone.0240097)

两版逐词模式使用相同的规范化 OCR 输入、词库和模拟反馈。整段模式另外使用训练正文中至少出现两次的英文双词短语，12 轮后共 1,580 条。下表统计 72 DPI 下剩余的词级编辑次数，越少越好。

| 轮数 | 模拟反馈 | 0.5.1 逐词 | 0.6.0 逐词 | 0.6.0 整段默认 | 0.6.0 整段全部采纳 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 1,237 | 1,237 | 1,237 | 1,237 |
| 1 | 73 | 1,217 | 1,216 | 1,225 | 1,216 |
| 3 | 198 | 1,198 | 1,197 | 1,202 | 1,196 |
| 6 | 357 | 1,180 | 1,177 | 1,188 | 1,177 |
| 9 | 516 | 1,160 | 1,158 | 1,173 | 1,158 |
| 12 | 784 | 1,148 | 1,145 | 1,168 | 1,145 |

第 12 轮逐词模式比旧版少了 3 次编辑。整段模式默认将 23 条较弱建议留给人工复核。全部采纳时，91 处修改共减少 92 次编辑，因为一个缺失的空格可能造成两次词级编辑。去掉短语表后，全部采纳时剩 1,146 次。144 DPI 下各模式均为 75 次。

为了与旧版使用相同输入，测试先将规范化后的词用单个空格连接。因此本表能衡量连写词拆分，不能衡量原始版面或换行恢复。跨行合并、字符位置、保护区间和线索别名另有回归测试。档位只表示证据强弱，不能保证弱建议都正确，也不能将回放轮数换算成实际使用月数。

### 多轮回放

前三篇的演示使用了针对图片手工配置的规则。为了检验这些方法能否用于新论文，我们先固定 0.5.0 版的算法，再用另外六篇论文做独立测试。这六篇论文的词汇和答案都没有进入学习库。

#### 六篇新论文的结果

每个分辨率都使用相同的 350 段双行正文，共 9,757 个参考词。固定测试读数后，每轮按上方顺序加入一篇开发论文。评分时采纳所有建议。最后两列表示 **72 DPI 下仍需修改的词级编辑次数**，越少越好。

| 完成轮数 | 项目词条 | 模拟反馈条数 | 0.4.0 版 | 0.5.0 版 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 1,909 | 1,909 |
| 1 | 365 | 73 | 1,909 | 1,900 |
| 3 | 865 | 198 | 1,908 | 1,867 |
| 6 | 1,459 | 357 | 1,907 | 1,836 |
| 9 | 2,000 | 516 | 1,907 | 1,813 |
| 12 | 2,524 | 784 | 1,906 | 1,803 |

第 12 轮结束时，0.5.0 版把词错误率从 19.57% 降至 18.48%，降低 1.09 个百分点。0.4.0 版降至 19.53%。新版少掉的 106 次编辑里，有 56 次复用了已知的纠错组合，50 次是此前没有出现过的错词和目标词组合。这 50 次中有 34 次的目标词从未作为反馈答案出现。全部 106 次的目标词都已收录在项目词库中。

#### 分开看词库与反馈

| 输入 | 原始编辑次数 | 只用词库 | 只用反馈 | 两者都用，0.5.0 版 |
| --- | ---: | ---: | ---: | ---: |
| 72 DPI | 1,909 | 1,909 | 1,888 | 1,803 |
| 144 DPI | 158 | 158 | 158 | 158 |

低清图中，两者配合优于单独使用。高清图中，两版的错误数都没有下降。第 12 轮时，六篇新论文里没有观察到增加编辑次数的建议。样本仍有限，不能保证自动采纳不会改错。

#### 测试方法

1. 从每篇论文第 3 页起，按排版及长度条件选取最多 60 段互不重叠的双行正文，排除前面第 2 页的演示用图。每段以 72 和 144 DPI 各渲染一次，放大两倍并加上白边，再由 Windows 英语（美国）OCR 识别。
2. 学习阶段只使用 12 篇开发论文中高清读数与 PDF 参考文本经规范化后完全相符的段落。提取词汇和相邻线索，再将低清读数与参考文本对齐。有可用线索且相差一至两个字符编辑的英文替换对作为模拟反馈，未经逐条人工确认。
3. 每个词的上下文取左右各最多两个词，提取学习线索时过滤常见虚词。使用 Unicode NFKC 规范化、大小写折叠、空白分词，并去掉词首尾常规标点。逐段对照 PDF 文本层。词错误率等于词的插入、删除和替换次数之和除以参考词数。

这是固定顺序的离线回放，使用同一种 OCR 引擎和相近的期刊版式。PDF 文本层也可能有分词误差。轮数不能换算成实际使用月数，采纳建议前仍要检查原文。

#### 原有十二篇论文的对照

[论文分组和来源](#paper-groups)列出了全部 18 篇论文。原来的十二篇分成四组，每次固定三篇测试，另九篇逐轮学习。各组汇总后共有 706 段、20,607 个参考词。这批样本参与过开发，评估新论文表现时应优先看前面的六篇独立测试。

| 输入 | 原始编辑次数 | 0.4.0 版九轮后 | 0.5.0 版九轮后 |
| --- | ---: | ---: | ---: |
| 72 DPI | 4,818 | 4,803 | 4,633 |
| 144 DPI | 336 | 337 | 336 |

低清图中，185 条建议减少了编辑次数，另有两条修改没有减少错误。第八轮净减少 186 次，第九轮净减少 185 次，说明增加反馈后效果也可能小幅回落。高清图中，旧版将 `then` 改成 `them` 的错误没有再出现。
