# 0.32.0a1 · Numeric fidelity

The headline counts **whole fields that exactly match the source**. A missing minus, changed case, different decimal separator or lost internal space fails that field. We normalize Unicode to NFC and strip outer whitespace. We never fold case or remove punctuation in this score. This differs from the alphanumeric character accuracy in previous charts.

## What we tested

The same 273 fields were rendered or captured at 100%, 75% and 50%, for 819 images per engine. Repeated scales share content. We used local GLM-OCR and Tesseract.js. The 0.31 baseline is the existing enlarged reading of each field, with bicubic 2× enlargement and 32 white pixels on each edge. This is a field crop, not a table retry. Two more readings use 3× grayscale and 4× thresholding. No reference values enter the reading process.

| Source | Images | GLM-OCR exact, 0.31 → 0.32 | Tesseract.js exact, 0.31 → 0.32 |
|---|---:|---:|---:|
| 33 real SQLite documentation cells | 99 | 99 → 99 | 97 → 97 |
| 64 pairs of generated values | 384 | 292 → 309 | 228 → 228 |
| 64 generated fields with known column formats | 192 | 91 → 147 | 111 → 111 |
| 48 new generated values after the formatting rule was fixed | 144 | 27 → 78 | 32 → 32 |
| Combined | 819 | 509 → 633 | 468 → 468 |

GLM-OCR returned formula markup for some degree signs, superscripts and other symbols. The optional preview renders a small set of complete expressions only when another reading supports the same rendering. It improved character distance in 127 cases, making 124 exact. Neither engine had a previously exact field become wrong in this sample. The original string remains available. This is a display improvement. There was no automatic repair of a missing digit or decimal point.

The generated fields are intentionally difficult and dominate the aggregate. The paired fields were used to inspect disagreements, and the format rule was developed after seeing some of the first three groups. The fourth group uses new values and related formats. The real cells are mostly plain numeric values from one documentation family. They provide little evidence about unit-rich documents.

## Warnings and limits

On the combined set, 175 enlarged GLM-OCR fields and 151 enlarged Tesseract.js fields would have appeared perfect after filtering to alphanumeric characters despite a strict mismatch. Some differences were spaces alone. Looking only at preview errors that remained after removing whitespace, the tool flagged 81 of 87 GLM-OCR errors and 258 of 314 Tesseract.js errors. It missed 6 and 56 respectively. This second measure retains case and punctuation.

Review has a cost. On 819 images GLM-OCR requested 322 checks, including 223 previews already matching the source. Tesseract.js requested 304, including 27 exact previews. Counts include requests to verify notation changes. Repeated crops can all produce the same wrong text. Of the 11 GLM-OCR and 36 Tesseract.js alternatives, only 5 and 23 respectively were exact. No alternative counted as an automatic fix.

In the separate 192-image column control we supplied the expected unit and decimal count for each column, never the answer. Ignoring whitespace, detected errors rose from 12/14 to 14/14 for GLM-OCR and from 53/65 to 65/65 for Tesseract.js. This control adds information and is excluded from the headline results. It does not guarantee detection on other fields.

[Aggregate counts](values32.json) · [Python and Skill examples](../skills/ocr-context-corrector/references/values.md)

## 中文说明

主图要求整个字段与参考文字一致，保留符号、单位大小写和内部空格，忽略首尾空白。每档 273 个字段中有 240 个人工难例，只有 33 个来自 SQLite 文档的真实单元格。三档复用相同内容。

GLM-OCR 多出的 124 个完全匹配字段都来自公式显示转换。负号、数字和小数点不会依据多数读数自动替换。两款引擎的候选都可能有误。排除纯空格差异后，普通检查仍分别漏报 6 和 56 个字段。给定已知列格式时，两款在 192 张对照图上的非空格错误均被标出。列格式属于额外信息，这组不重复计入主图。
