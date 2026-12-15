# 0.26.0a1 · Transfer to new English names

This is a controlled stress test. We designed it to expose errors when legitimate names resemble past OCR mistakes. It measures simulated feedback on synthetic panels. It cannot predict the benefit of long-term use in a live project.

Each of 120 panels contains eight rows of category, name and location. Four fonts appear across the panels. The same panels were rendered at 100%, 75% and 50% (16, 12 and 8 CSS-equivalent pixels). Each scale contains 22,935 alphanumeric reference characters. The 360 images are correlated. The source strings were available independently of OCR.

We ran local GLM-OCR and Tesseract.js on each original and on a 2× bicubic enlargement with a 32-pixel border. No per-image selection. The headline metric is 100 × (1 − total character edit distance / reference length) after NFKC normalization, case folding and filtering to ASCII letters and digits. The four project variants share the same enlarged reading. We score `project_text` before general document cleanup.

| Key | Input and feedback |
|---|---|
| N | Native OCR |
| B | Enlarged and padded OCR |
| G | B plus 0.25 guarded review with transfer |
| C | B plus 0.26 contextual review with transfer disabled |
| T | B plus 0.26 contextual review with transfer enabled |
| K | T plus 24 simulated confirmations of legitimate spellings in specific locations |

Each engine reused its own 500 simulated corrections from the 0.25 training set. The K examples target known conflicts and were specified before the new OCR run. They give K more information. Only compare C and T to isolate transfer. All groups shared the project vocabulary of 96 existing and 80 new listed names. The 80 new listed names, 80 unlisted names and 80 one-letter neighbors were absent from correction feedback. Each appears three times per scale. The remaining two rows per panel cover a familiar name and a conflict control.

| Engine | B errors | G | C | T | K | T fixed / damaged words vs B | K fixed / damaged words vs B |
|---|---:|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 62 | 285 | 167 | 162 | 56 | 6 / 86 | 6 / 3 |
| Tesseract.js | 2,728 | 2,772 | 2,805 | 2,749 | 2,657 | 72 / 99 | 72 / 11 |

Errors are character edits. Fixed and damaged counts compare aligned reference words. A wrong word can change to another wrong word. Of 720 listed name slots per engine, transfer fixed 5 of 6 GLM-OCR mistakes and 45 of 111 Tesseract.js mistakes. It also damaged 3 GLM-OCR neighbor slots. Neither engine improved on unlisted names. Gains depend on cue quality and explicit keeps. Even K lost at full size. Do not enable automatic replacement on this evidence.

The local evaluation bundle includes inputs, per-image results and replay scripts. The repository stores [aggregate distances](transfer26.json). Run `python benchmarks/render.py --check` to verify the charts. Older comparisons retain their original test sets and versions.

## 中文说明

本实验特意加入了看起来像历史错字的合法名称。每档 120 张合成面板，三个尺寸复用了同一批内容。每款引擎各用了 500 条旧纠错记录。G、C、T 的反馈预算相同，只有 K 额外得到 24 条针对已知冲突的模拟保留反馈。比较 C 和 T 可以单独观察跨词迁移。表中错误数按字符编辑距离计算，改对和误改按对齐后的词位计算。

在词库内的新名称上，GLM-OCR 改对 5 个词位，Tesseract.js 改对 45 个。GLM-OCR 同时误改了 3 个近似名称。两款在词库外新词上均未见收益。即使加入保留反馈，两款在原尺寸的结果也略有退步。请将这一功能用于人工复核。实际项目的长期收益仍需独立验证。
