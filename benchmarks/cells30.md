# 0.30.0a1 · Table omissions and reading order

[Usage](../skills/ocr-context-corrector/references/cells.md) · [Held-out distances](cells30.json)

The optional table reader checks whether a full-image reading has skipped cells or mixed the lines of neighboring columns. A changed preview always requests review. Existing OCR calls do not start extra model runs.

## What changed on held-out rows

The evaluation set contains 91 distinct English table rows from 20 SQLite documentation pages. We chose the crops before scoring the final rule and kept their source text out of inference. Nineteen rows come from pages absent from the first development batch. The other 72 share pages with development examples. The same row appears at 100%, 75% and 50%. These 273 images share content. They represent one documentation family.

| Engine | Native accuracy | 0.29 padded 2× | 0.30 cells | Change in percentage points | Character errors | Improved / worse images |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 97.053% | 99.234% | 99.706% | +0.472 | 164 → 63 | 7 / 0 |
| Tesseract.js | 84.963% | 92.822% | 93.808% | +0.985 | 1,537 → 1,326 | 14 / 0 |

Five distinct rows benefited with GLM-OCR and ten with Tesseract.js. Perfect alphanumeric readings rose from 257 to 264 images and from 156 to 168 respectively. On the 19 rows from additional pages, pooled character errors fell from 47 to 0 and from 359 to 249. The other 72 rows accounted for 117 → 63 and 1,178 → 1,077. The small number of improved rows limits how far these findings generalize.

Each size contains 7,138 reference letters and digits. Accuracy is one minus summed character edit distance divided by summed reference length after NFKC normalization, case folding and filtering to ASCII letters and digits. The local evaluation also scores punctuation and case separately. Exactness here does not establish correct formulas, spacing or spreadsheet structure.

## Controls, time and limits

We compared direct OCR with bicubic 2× enlargement and 32 white pixels on each side. Both versions share the identical enlarged reading. The table reader reuses that text and the same engine for crops. The scores exclude general text cleanup. Adding the earlier light cleanup to both sides gives 164 → 63 errors for GLM-OCR and 1,536 → 1,325 for Tesseract.js.

On 273 held-out images GLM-OCR retried regions in 57 images with 180 extra calls. Tesseract.js retried 60 images with 206 extra calls. For timing we selected every sixth full-size image by numeric ID across the two real sets and the synthetic set, 37 crops in all. We warmed up the model, alternated execution order and timed one serial pass per configuration, excluding file loading. GLM-OCR took 8.21 s for the enlarged baseline and 16.29 s with retries (1.98×). Tesseract.js took 5.93 s and 8.85 s (1.49×). These measurements depend on hardware and table layout.

| Other sets, shown separately | Images | GLM-OCR errors | Tesseract.js errors |
|---|---:|---:|---:|
| Development rows from SQLite docs | 294 | 143 → 89 | 2,720 → 2,316 |
| Generated wrap and empty-cell cases | 72 | 0 → 0 | 1,767 → 1,515 |
| Earlier 0.29 table crops | 57 | 36 → 0 | 545 → 240 |
| Earlier non-table controls | 324 | 8 → 8 | 779 → 779 |

Initial grid-only processing on the 98 development rows gave 143 and 2,350 errors. The added reading-order rule addresses a detached word in a wrapping column. It was developed after inspecting these examples. The table mode recovered four omitted cells at each of two scales on the old GLM-OCR example. At half size, that row was already correct. Tesseract.js still disagreed on the half-size row and the preview retained the original reading.

Real rows came from locally rendered SQLite documentation HTML. Reference text came from the cells in DOM order. The synthetic subset contains original multi-line labels, blank cells and numbers. The local evaluation folder keeps images, outputs and crop logs separate from the public code.

## 中文说明

主图采用后留出的 91 个表格行区域，每行三种尺寸。19 行来自开发组未使用的页面，72 行是同页不同内容。GLM-OCR 有 5 行受益，Tesseract.js 有 10 行受益。与放大加边相比，字符错误分别减少 61.6% 和 13.7%。这些比例反映错误减少，正确率分别提升 0.472 和 0.985 个百分点。

计时涵盖 37 张原尺寸样本。重读会增加本地调用，普通文字默认不启用。新旧测试均未观察到单图英数错误增加，但无边框、合并单元格、复杂公式和大表格仍需人工检查。无边框规则只移动原文中已有的词，不凭空补格。
