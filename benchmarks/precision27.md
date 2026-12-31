# 0.27.0a1 · When a former OCR error is a valid name

If a reader once confused two letters, the same spelling can still be correct in another location. Flattened rows can put the wrong location in reach of a name. Precision mode checks both immediate neighbors before changing a single English word in the project preview.

## Test design

We froze 120 synthetic eight-row panels at three sizes, with 22,812 reference letters and digits per size. We used Calibri, Cambria, Tahoma and Verdana. The images measure 388 × 176, 291 × 132 and 194 × 88 pixels, with nominal 16, 12 and 8 px type. Forty panels reverse the order of the category and location. Each panel has two familiar names, two new catalog names, two similar names, one unlisted name and one legitimate spelling that matches a past OCR mistake. Collision cases are deliberately common. Old training feedback and catalog names recur. The three scales share content.

Local GLM-OCR and Tesseract.js each read the 360 images twice, directly (N) and after bicubic 2× enlargement with 32 white pixels on every edge (B). Both versions take B as input. T uses 0.26 contextual review with transfer. P uses 0.27 precision with transfer. Both reuse the same 500 simulated corrections per engine without extra keep labels. Reference text comes from the panel generator. Project review receives the OCR text, catalog and feedback. The comparison uses `project_text` before general cleanup.

Character accuracy is one minus summed edit distance divided by summed reference length after NFKC normalization, case folding and filtering to ASCII letters and digits. Fixed and damaged counts use aligned reference word positions relative to B. Insertions and partial changes can affect character distance without changing those counts.

| Engine | N errors | B errors | T errors | P errors | T fixed / damaged | P fixed / damaged | Review candidates T → P |
|---|---:|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 7,552 | 98 | 153 | 98 | 5 / 42 | 0 / 0 | 191 → 238 |
| Tesseract.js | 18,399 | 1,130 | 1,147 | 1,105 | 29 / 36 | 22 / 0 | 205 → 248 |

Precision deferred 90 additional proposals for review, including 12 that would have helped. GLM-OCR retained the enlarged reading on every trial image. Tesseract.js saved 25 character edits, all at half size. No damage was observed in P on this set. Rarer false edits remain possible. The optional mode does not promise safety for general text.

A separate experiment allowed a second native reading to support a repeated correction. It made no difference here and introduced two false edits on older GLM-OCR panels. The product does not request a second reading.

## Regression checks

On 0.26 panels with 500 corrections, T → P reduced GLM-OCR errors from 162 to 54 and Tesseract.js errors from 2,749 to 2,672. With 24 extra keep labels, the Tesseract.js result worsened from 2,657 to 2,672. On 0.25 name cards with only one catalog cue, T → P raised errors from 34 to 44 and from 7,092 to 7,218 respectively. Both versions tied on the earlier English passages. Use the older mode if a project relies on a single cue and manual review is available.

See [aggregate distances](precision27.json) and [usage](../skills/ocr-context-corrector/references/precision.md). The separate local evaluation folder provides predictions and offline scoring scripts. Historical studies use other samples.

## 中文说明

测试刻意安排了同名冲突和 OCR 合并行后容易串用的线索。两版使用相同的放大加边结果，每款引擎各用 500 条模拟纠错记录，未追加保留反馈。三个尺寸重复使用同一批内容。字符正确率忽略大小写、空白和标点。词位按参考文本对齐，字符编辑距离另算。

严格模式将 90 条旧建议转入待核列表，其中 78 条原本会改错，另有 12 条能改对。GLM-OCR 在新样本上没有改动放大结果，Tesseract.js 只在半尺寸时少了 25 个字符错误。旧版单线索名称卡出现退步。额外读取一次原图没有提高新样本正确率，旧面板上还出现两次误改，因此未在产品中启用。合成样本不能代表长期真人使用效果。
