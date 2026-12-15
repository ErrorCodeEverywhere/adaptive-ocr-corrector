# 0.33.0a1 · What can a second reader catch?

The new review mode keeps the primary preview unchanged. It adds a request when the second engine consistently reads a different, parseable value beyond spacing. A mismatch counts as an error here when the primary preview differs from the reference after Unicode NFC normalization and removal of whitespace. Case, signs, decimal separators, symbols and units count. This diagnostic differs from the stricter 0.32 field match on the homepage, which also counts internal spaces.

## New batch

We rendered 120 new values at 100%, 75% and 50% for 360 images. Of the 120, 48 were drawn from the local [OpenStax Astronomy 2e source](https://github.com/OpenStax/osbooks-astronomy/tree/dff6acf8df597ceda73985308f838ed38417a606) and 72 were constructed to stress signs, units, powers, comparisons and currency. These are newly rendered crops, not original textbook screenshots. Sizes share content. No new reference string exactly duplicates an earlier 0.32 field.

| Primary → secondary | Wrong fields | Detected before | Detected after | New false alerts | Still missed | All review requests |
|---|---:|---:|---:|---:|---:|---:|
| Tesseract.js → GLM-OCR | 138 | 111 | 122 | 0 | 16 | 136 → 147 |
| GLM-OCR → Tesseract.js | 45 | 33 | 33 | 10 | 12 | 102 → 112 |

With Tesseract.js first, the 11 new alerts all exposed errors in this set. Ten were on constructed fields and one was on a textbook value. The 25 previous requests on fields matching the reference under this metric remain. With GLM-OCR first, all 10 new alerts concerned already correct values. The two engines agreed on an incorrect value in 10 images. In all ten shared mismatches, a keyboard hyphen replaced a mathematical minus sign. Of the 16 missed Tesseract.js errors, the other six involved decimal points, units or a comparison operator. On the 819 earlier crops, the first direction added 32 useful alerts and no false alerts. The reverse added nine false alerts and no useful alerts.

The second engine helps most here when a workflow already uses Tesseract.js. GLM-OCR alone started with fewer errors. Cross-checking did not reduce automatic error counts or review volume. It uses six calls per field by default. The result does not establish accuracy on other documents, languages or engines.

## Method

Both engines independently read the same pixels using the 0.32 pipeline. The primary reading is the existing value preview. The secondary must supply at least one corroborating retry, agree across its available views after supported notation rendering and pass format checks. Weak disagreements are exposed separately. We verified that the saved 0.32 outputs matched on all 1,638 earlier engine and image pairs. Reference strings entered only during scoring. Both CLI directions were also tested live on three examples.

The [homepage overview](overview33.py) draws from the 0.24 English prose subset (400 passages, excluding UI strings), 0.31 table study (119 rows) and 0.32 field study (273 fields). It preserves their historical versions and scoring rules. The new 0.33 comparison measures review requests and appears separately. [Counts](cross33.json) · [API and CLI](../skills/ocr-context-corrector/references/cross.md)

## 中文说明

本轮只统计去掉空白后仍有差异的数值字段。两款引擎分别读取同一张图，不改变主引擎文字。Tesseract.js 主读时，检出比例从 111/138 提高到 122/138，漏报从 27 降到 16，新增 11 条复核请求。反过来，GLM-OCR 主读时多了 10 条误报，漏报仍有 12 条。两款同时读错且彼此一致的 10 张都是数学负号与键盘短横的字形差异。其余 6 个 Tesseract.js 漏报涉及小数点、单位或比较符。

若能自由选择主引擎，本批数据中 GLM-OCR 自身的错误更少。已在使用 Tesseract.js 的流程可按需增加 GLM-OCR 核对。两种方向都保留原文，新增提示不计入自动修复。
