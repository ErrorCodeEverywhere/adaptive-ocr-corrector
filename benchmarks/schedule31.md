# 0.31.0a1 · How many table retries can we skip?

The optional [smart mode](../skills/ocr-context-corrector/references/cells.md) keeps the full 0.30 path available. It uses the first reading, ink distribution and grid geometry to skip likely redundant work. On long descriptions it can check short labels first. It also stops an impossible recovery when the remaining budget cannot cover verification.

## Accuracy and additional calls

The comparison uses 119 new rows from local SQLite and Python documentation, each at 100%, 75% and 50%. The rows differ from the earlier benchmark, although pages and templates can recur. The selector was fixed before we scored these 357 crops. Some of the 1,020 earlier images served as development examples. We report that regression set separately.

| New images | Padded 2× errors | Full errors | Smart errors | Extra calls, full → smart |
|---|---:|---:|---:|---:|
| GLM-OCR | 150 | 77 | 77 | 134 → 67 |
| Tesseract.js | 1,665 | 1,408 | 1,408 | 196 → 149 |

All savings on the new set came from the 267 SQLite crops. None of the 90 Python crops triggered local retries in either mode. Among all new images, 236 did not pass the grid or column checks. Full and smart modes returned the same preview text at every size. A preview can still be wrong. The two modes can return different cell details, warnings and decisions.

On 1,020 earlier images, GLM-OCR calls fell from 930 to 179 and Tesseract.js calls from 1,012 to 812. No preview text changed. A preliminary selector skipped three useful Tesseract.js repairs during development. We added a separate check for short labels to reduce this risk. This is an empirical check, not a guarantee for other documents.

We ran native and enlarged OCR, then stored the local crop calls. Replay verified the input pixels and mode of every call and used the same readings up to the selected stopping point. This separates scheduling from model variability. Character accuracy is one minus pooled edit distance divided by reference length after NFKC normalization, case folding and filtering to ASCII letters and digits. The reference strings came from table cells in the rendered pages. Scores exclude downstream text cleanup. Repeated scales are correlated.

## Measured time

The timing batch included the earlier 37 crops and 24 new crops, all at full size. We used a warm local model and rotated padded 2×, full and smart runs for each image across three rounds. Each mode ran separately on the actual engine. Times below are median batch seconds, excluding PNG decoding and model startup.

| Engine | Images | Padded 2× | Full | Smart | Time saved vs full |
|---|---:|---:|---:|---:|---:|
| GLM-OCR | 37 previous | 7.96 | 16.12 | 8.54 | 47.0% |
| GLM-OCR | 24 new | 4.61 | 5.96 | 5.04 | 15.5% |
| GLM-OCR | 61 total | 12.51 | 22.09 | 13.57 | 38.6% |
| Tesseract.js | 37 previous | 4.94 | 7.51 | 5.71 | 24.0% |
| Tesseract.js | 24 new | 2.30 | 3.03 | 2.46 | 18.8% |
| Tesseract.js | 61 total | 7.24 | 10.55 | 8.17 | 22.5% |

The combined timing sample includes older development examples. Local timing depends on hardware, model and layout. The separate 24-image results are a better guide to the gain on unfamiliar rows in this test. [Chart data](schedule31.json)

## 中文说明

119 行新内容各测三档。两版逐图预览文字一致，但按需模式可能省略单元格明细和部分复核提示。GLM-OCR 额外调用减少 50%，Tesseract.js 减少约 24%。全部节省来自 SQLite 表格，Python 文档组没有触发重读。

计时采用真实引擎，分别测 37 张旧图和 24 张新图，取三轮总用时中位数。合计 61 张图上，按需模式比放大加边多用 8.5% 和 12.9% 的时间。只看 24 张新图，比完整重读分别省时 15.5% 和 18.8%。关键数字和疑似缺格仍应核对原图。
