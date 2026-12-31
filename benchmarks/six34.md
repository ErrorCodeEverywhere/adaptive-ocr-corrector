# 0.34.0a1 · Six local OCR engines on the same crops

This evaluation extends the [0.31 table study](schedule31.md) and [0.32 numeric study](values32.md) to all six readers. The recognition and review logic is unchanged from 0.33. This release adds matched results, including enlargement without padding. No model or route was chosen using reference answers.

## Tables

The same 119 English rows (89 SQLite and 30 Python documentation rows) were tested at 100%, 75% and 50%. The 357 images contain 25,050 reference letters and digits. We score one minus pooled character edit distance divided by reference length after NFKC normalization, case folding and filtering to ASCII letters and digits. This score cannot establish that formulas, punctuation or cell boundaries are correct.

| Reader | Native | 2× only | Padded 2× | Smart retries | Gain vs padding (pp) | Improved images vs padding |
|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 96.854% | 99.082% | 99.401% | 99.693% | +0.291 | 5 |
| Qwen3-VL-2B | 88.060% | 98.830% | 99.521% | 99.665% | +0.144 | 2 |
| PaddleOCR-VL-1.8 | 98.112% | 98.279% | 97.788% | 98.128% | +0.339 | 7 |
| PP-OCRv5 | 93.333% | 96.240% | 96.020% | 97.401% | +1.381 | 10 |
| Tesseract.js | 85.669% | 94.431% | 93.353% | 94.379% | +1.026 | 17 |
| Windows OCR | 41.681% | 83.138% | 87.329% | 88.499% | +1.170 | 8 |

Each reader improved over its padded input. No individual crop had more alphanumeric edits after local review than after padding alone. Against unpadded 2×, PaddleOCR-VL and Tesseract.js lost 0.152 and 0.052 percentage points respectively. GLM-OCR and Qwen finished seven character edits apart (77 versus 84). Qwen hit its output limit on two native half-size crops. Both readings remain in the results.

## Numeric fields

These are exact matches on 819 crops. A differing sign, symbol, case or internal space fails a field. Only outer whitespace and Unicode NFC normalization are allowed. One size contains 33 real SQLite cells and 240 generated stress cases. Repeated sizes share the same content. The 99 real cell crops are mostly simple numbers.

| Reader | Native | 2× only | Padded 2× | Preview | Exact / 819 | Real cells / 99 |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3-VL-2B | 94.51% | 95.48% | 97.07% | 97.07% | 795 | 99 |
| PP-OCRv5 | 80.10% | 85.59% | 84.25% | 84.25% | 690 | 99 |
| GLM-OCR | 67.28% | 63.25% | 62.15% | 77.29% | 633 | 99 |
| PaddleOCR-VL-1.8 | 76.80% | 77.05% | 75.95% | 75.95% | 622 | 99 |
| Tesseract.js | 33.33% | 57.02% | 57.14% | 57.14% | 468 | 97 |
| Windows OCR | 0.00% | 27.35% | 40.78% | 40.78% | 334 | 84 |

Only GLM-OCR gained exact fields after padding. Its additional 124 exact matches came from rendering supported formula notation. Other readers can still flag conflicting readings. No suggested numeric change was accepted automatically. Qwen already reached its final score after padding.

**Why did Windows OCR score zero on native fields?** All 819 native crops returned empty text twice on this machine. Their heights were only 11–38 pixels. Adding a 32 px white border without enlarging the text produced 644 nonempty returns, 236 of them exact. At 50% scale, doubling alone still returned no exact fields. The result is specific to these small crops and this Windows environment.

## Protocol

* Every engine used the same image IDs and pixel hashes. Input order was shuffled with seed 340015. Each crop served as its own control. The three sizes of each row or value are correlated. The combined numbers describe this sample and do not establish an engine ranking on unrelated documents.
* Direct reads use the image as supplied. The 2× control uses bicubic enlargement. Padding adds 32 white pixels per edge. Table review uses the same engine on local regions with smart scheduling and a limit of 16 extra calls. Numeric review uses two more views from that engine, without a supplied column format. No cloud model, personal vocabulary or extra OCR engine entered these two tasks.
* Windows Media OCR used installed en-US data. Paddle used local PP-OCRv5 mobile detection and the English mobile recognizer. The other readers were Tesseract.js with local English data and three [local vision profiles](../skills/ocr-context-corrector/references/vision-models.json). Vision reads used temperature 0, seed 42 and a 384-token limit.
* Native, padded and processed readings from the earlier GLM-OCR and Tesseract.js runs were reused and replayed. The new 2×-only controls and all four remaining readers were run locally. This is a paired accuracy study. Runtime comparisons across these runs would be misleading.
* The headline English prose section uses the original [0.24 data](independent.md), excluding 100 UI samples per size. Only in that historical section can Windows and Tesseract.js Auto use a Paddle line model. The six-reader test does not expand the separate [two-engine check](cross33.md).

[Matched counts](six34.json) · [Table usage](../skills/ocr-context-corrector/references/cells.md) · [Numeric usage](../skills/ocr-context-corrector/references/values.md)

## 中文说明

六款引擎各自处理同一批 357 张表格图和 819 张数值图。表格忽略大小写与标点，数值要求整个字段完全一致。三个尺寸复用同一批内容。普通英文正文沿用 0.24 的历史结果。此次补测没有改动识别算法，也未新增双引擎组合。

表格重读相对放大加边在六款引擎上均有收益。不过 PaddleOCR-VL-1.8 和 Tesseract.js 的最终结果略低于只放大。数值组里，Qwen 在放大加边后已达 795/819。只有 GLM-OCR 在此基础上额外增加 124 个完全匹配字段，收益来自还原公式符号。待核候选没有计为修复。

Windows OCR 对高度 11～38 像素的数值原图连续两轮全部空读。只加白边就有 644 张返回文字，236 张完全正确。Qwen 在两张半尺寸表格原图上达到输出长度限制。所有空读和截断均保留。
