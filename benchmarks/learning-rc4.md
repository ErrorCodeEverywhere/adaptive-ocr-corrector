# RC4 · Can one correction help with other words?

[中文结果](#跨词学习实测) · [Counts](learning-rc4.csv) · [Try it](../installer/LEARNING.md) · [RC3](learning-rc3.md)

## Default mode

One confirmation of `Quilcrest → Quillcrest` with the cue `registry` helped with six other words, including `colision → collision` and `satelite → satellite`. The 360 rendered English images cover 60 new words, two templates and three scales (100%, 50%, 40%). We deliberately included 36 words containing **ll**. No project terms were supplied. Both versions received the same Tesseract.js readings and one simulated confirmation from the teaching set.

| Tesseract.js | Reader alone | RC3 | RC4 | Exact sentences, RC3 → RC4 |
|---|---:|---:|---:|---:|
| Direct | 91.693% | 91.693% | 91.779% | 200 → 203 |
| Smart | 99.514% | 99.514% | 99.514% | 325 → 325 |

Direct character errors fell from 958 to 948 out of 11,532 reference characters. Ten images improved, none regressed. Smart mode stayed at 56 errors. An early version also changed `bilon` to `billon` when the answer was `billion`. We used this set to tighten the short-word guard. Treat these as development results, not an independent estimate for ordinary prose.

## Complete list mode (optional)

426 more generated images use a fixed registry template, eight fonts and the same three scales. We reserved 48 words for teaching and 94 different words for testing. Every size of a word stays on the same side. The 286-entry dictionary includes **all target spellings** and unused names. This tests transfer to unconfirmed words in a known catalog. It does not test discovery of unknown names. Both versions received the same dictionary and the same confirmed training errors. Only the teaching answers were used to simulate feedback.

| Reader | Reader alone | Dictionary before feedback | RC3 | RC4 with complete list | Exact / 282, RC3 → RC4 |
|---|---:|---:|---:|---:|---:|
| Tesseract.js direct | 96.401% | 96.439% | 96.451% | 96.679% | 153 → 161 |
| Tesseract.js smart | 99.328% | 99.354% | 99.354% | 99.366% | 261 → 261 |
| Windows smart | 87.731% | 87.782% | 87.782% | 87.845% | 178 → 180 |
| Windows direct | 33.333% | 33.333% | 33.333% | 33.333% | 94 → 94 |

Each row covers 7,890 reference characters. In row order, we simulated 19, 6, 6 and 0 confirmations. Direct Windows OCR returned no text for all 188 reduced images. Both smart rows include image processing before project review. All gains came from the smaller sizes. The default RC4 preview matched RC3 on this set, both with and without the dictionary. Undo restored the pre-feedback outputs in all trials.

**Do not enable complete list mode on open-ended text.** In a deliberately adverse text-only check, we replaced one letter in each of 72 names and treated the new spellings as correct. All 72 were wrongly changed with complete list mode enabled. Defaults changed zero. This test exposes a failure mode, not its prevalence. Replaying historical GLM readings (540 evaluation images) and six readers (72 per reader) showed no further gain from feedback.

Accuracy is 100 × (1 − total character edit distance / total reference length), with whitespace removed and case and punctuation retained. Exact means zero such edits. The 0.41 six-engine chart uses other images and a different evaluation. These measurements cover local post-processing, not OCR model training.

## 跨词学习实测

**默认模式**只确认一次 `Quilcrest → Quillcrest`，线索为 `registry`，不导入项目词库。360 张自制英文图含 60 个新词，每词两种句式、三档尺寸。特意选了 36 个包含双写 l 的词。Tesseract.js 直读的字符错误从 958 降至 948，10 张改善，涉及 6 个词，整句全对从 200 增至 203。按需模式仍错 56 个字符。初版曾把 `bilon` 补成 `billon`，原词却是 `billion`。据此收紧短词保护，这组结果包含调试，不能直接外推到普通文章。

**完整名单模式**使用另外 426 张图。48 个教学词和 94 个测试词互不重复，每个词分别渲染为 100%、50%、40% 三档。模拟人工确认只使用教学图答案。两版读取相同的 286 项词库，其中包含所有目标拼写。测试集 282 张，每个引擎和模式分别按 7,890 个非空白字符计分。正确率保留大小写与标点，按总编辑距离计算。第二张表依次列出引擎输出、只加词库、RC3 学习后、RC4 开启完整名单模式学习后、整句全对数。Windows 直读在 188 张缩小图上没有输出。各组撤回后均恢复学习前预览。

完整名单下，Tesseract.js 直读从 280 错降至 262 错，按需从 51 错降至 50 错，Windows 按需从 964 错降至 959 错。改善都在缩小图上。这组图保持默认模式时，无论是否提供词库，RC4 都与 RC3 持平。六引擎历史回放同样持平。

**名单不全时请关闭该模式。** 另造 72 个词库外的正确名称，每个都只与已知名称相差一个字母。开启完整名单模式时误改 72 个，默认模式误改 0 个。这个刻意构造的反例说明名单不完整时的风险，不能用来推断日常误改率。
