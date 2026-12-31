<!-- ocr-chart:start -->
# Historical benchmarks · 1.0.0

[Current README](README.md) · [中文](README.zh-CN.md) · [Methods](benchmarks/six100.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/six100-en-mobile.svg">
  <img src="benchmarks/six100-en.svg" width="100%" alt="1.0.0 historical six-engine comparison">
</picture>
<!-- ocr-chart:end -->

<!-- ocr-comparison:start -->
## OCR comparison

### 1.0.0 · Six readers on matched inputs

Python uses smart page mode. Full runs the standalone Skill with strict review and English proofreading. Exact counts and total time refer to the full workflow.

| Scale | Reader | Direct | 2× | Python | Full | Exact / 48 | Seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| 100% | GLM-OCR | 95.856% | 97.368% | 98.353% | 98.353% | 35 | 10.65 |
| 100% | Tesseract.js | 86.790% | 87.060% | 98.518% | 98.518% | 36 | 11.01 |
| 100% | PaddleOCR-VL-1.8 | 96.374% | 96.540% | 98.601% | 98.601% | 43 | 12.49 |
| 100% | PP-OCRv5 | 86.676% | 86.656% | 98.063% | 98.063% | 26 | 37.00 |
| 100% | Windows OCR | 97.783% | 97.928% | 97.617% | 97.617% | 20 | 1.29 |
| 100% | Qwen3-VL-2B | 94.944% | 96.519% | 98.270% | 98.270% | 34 | 16.11 |
| 75% | GLM-OCR | 96.467% | 95.835% | 98.964% | 98.964% | 33 | 8.71 |
| 75% | Tesseract.js | 85.081% | 86.189% | 97.990% | 97.990% | 33 | 9.77 |
| 75% | PaddleOCR-VL-1.8 | 95.234% | 95.659% | 99.161% | 99.161% | 38 | 10.97 |
| 75% | PP-OCRv5 | 84.936% | 86.707% | 98.746% | 98.746% | 27 | 33.67 |
| 75% | Windows OCR | 92.261% | 95.959% | 95.866% | 95.866% | 9 | 1.09 |
| 75% | Qwen3-VL-2B | 90.147% | 96.819% | 98.860% | 98.860% | 31 | 14.18 |
| 50% | GLM-OCR | 40.945% | 95.493% | 98.177% | 98.177% | 31 | 7.50 |
| 50% | Tesseract.js | 21.115% | 78.802% | 90.427% | 90.427% | 1 | 7.41 |
| 50% | PaddleOCR-VL-1.8 | 93.659% | 92.851% | 98.177% | 98.177% | 32 | 10.29 |
| 50% | PP-OCRv5 | 80.180% | 81.465% | 97.379% | 97.400% | 15 | 31.03 |
| 50% | Windows OCR | 4.051% | 41.794% | 39.940% | 39.940% | 0 | 1.04 |
| 50% | Qwen3-VL-2B | 48.104% | 95.099% | 97.980% | 97.980% | 28 | 13.15 |

[Methods / 方法](benchmarks/six100.md) · [Data / 数据](benchmarks/six100.csv)

### 0.41 · Six readers on matched inputs

Each reader processed all 144 images with four policies in rotating order after warm-up. Seconds cover 0.41 smart mode. Other work overlapped part of the run, so timings cannot rank readers.

| Scale | Reader | Direct | 2× | 0.40 | 0.41 | Exact / 48 | Seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| 100% | GLM-OCR | 95.856% | 97.368% | 98.270% | 98.353% | 35 | 12.47 |
| 100% | Tesseract.js | 86.790% | 87.060% | 98.518% | 98.518% | 36 | 15.62 |
| 100% | PaddleOCR-VL-1.8 | 96.374% | 96.540% | 98.581% | 98.601% | 43 | 13.31 |
| 100% | PP-OCRv5 | 86.676% | 86.656% | 97.980% | 98.063% | 26 | 47.48 |
| 100% | Windows OCR | 97.783% | 97.928% | 97.513% | 97.617% | 20 | 1.67 |
| 100% | Qwen3-VL-2B | 94.944% | 96.519% | 98.166% | 98.270% | 34 | 15.37 |
| 75% | GLM-OCR | 96.467% | 95.835% | 98.902% | 98.964% | 33 | 8.50 |
| 75% | Tesseract.js | 85.081% | 86.189% | 97.980% | 97.990% | 33 | 14.04 |
| 75% | PaddleOCR-VL-1.8 | 95.234% | 95.659% | 99.119% | 99.161% | 38 | 11.32 |
| 75% | PP-OCRv5 | 84.936% | 86.707% | 98.684% | 98.746% | 27 | 44.11 |
| 75% | Windows OCR | 92.261% | 95.959% | 95.825% | 95.866% | 9 | 1.43 |
| 75% | Qwen3-VL-2B | 90.147% | 96.819% | 98.798% | 98.860% | 31 | 14.19 |
| 50% | GLM-OCR | 40.945% | 95.493% | 98.177% | 98.177% | 31 | 7.46 |
| 50% | Tesseract.js | 21.115% | 78.802% | 90.427% | 90.427% | 1 | 10.61 |
| 50% | PaddleOCR-VL-1.8 | 93.659% | 92.851% | 98.177% | 98.177% | 32 | 10.71 |
| 50% | PP-OCRv5 | 80.180% | 81.465% | 97.379% | 97.379% | 15 | 38.01 |
| 50% | Windows OCR | 4.051% | 41.794% | 39.940% | 39.940% | 0 | 1.44 |
| 50% | Qwen3-VL-2B | 48.104% | 95.099% | 97.980% | 97.980% | 28 | 12.85 |

[Results and limitations / 分项结果与局限](benchmarks/six41.md) · [Data / 数据](benchmarks/six41.json)


#### Earlier 0.41 study

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/prose41-en-mobile.svg">
  <img src="benchmarks/prose41-en.svg" width="100%" alt="English character accuracy and missed errors">
</picture>

0.41 flags more small text for review. The quote preview looks for visual evidence in a column’s first glyph. The additional flags increase review work.

[Methods and limits](benchmarks/prose41.md) · [Earlier results](#ocr-comparison)

### 0.41 · Small text and quotation marks

The two live readers processed the same 144 images separately. Replay excludes model time. Review counts refer to images.

| Set | Version | Accuracy | Flagged | Exact but flagged | Missed |
|---|---|---:|---:|---:|---:|
| Tesseract.js | 0.40 | 95.642% | 47 | 16 | 44 |
| Tesseract.js | 0.41 | 95.645% | 75 | 23 | 22 |
| Windows OCR | 0.40 | 77.759% | 49 | 4 | 72 |
| Windows OCR | 0.41 | 77.808% | 80 | 8 | 43 |
| Replay 1,500 | 0.40 | 99.358% | 720 | 517 | 384 |
| Replay 1,500 | 0.41 | 99.390% | 898 | 631 | 305 |
| Replay 162 | 0.40 | 99.781% | 106 | 89 | 11 |
| Replay 162 | 0.41 | 99.781% | 124 | 104 | 8 |

[Method / 方法](benchmarks/prose41.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#small-text-and-quotes)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/clean40-en-mobile.svg">
  <img src="benchmarks/clean40-en.svg" width="100%" alt="Fresh accuracy including symbols · 0.39 92.64% → 0.40 99.78%">
</picture>

0.40 offers plain text for complete HTML tables with visible row rules and keeps the original reading. Fewer review flags on simple paragraphs can hide errors. Use `--strict-review` to keep single-region warnings.

[Live tests, replay and missed errors](benchmarks/clean40.md) · [Earlier results](#ocr-comparison)

### 0.40 · Table text and review

New crops use new content from the same source families. Replay uses saved 0.39 calls. Missed counts images with a character difference and no review flag.

| Set | Version | Accuracy | Exact | Flagged | Exact but flagged | Missed |
|---|---|---:|---:|---:|---:|---:|
| Live | 0.39 | 92.643% | 129/162 | 160 | 127 | 0 |
| Live | 0.40 | 99.781% | 134/162 | 106 | 89 | 11 |
| Live | 0.40 strict | 99.781% | 134/162 | 162 | 134 | 0 |
| Replay | 0.39 | 94.428% | 883/1500 | 1203 | 876 | 290 |
| Replay | 0.40 | 99.358% | 913/1500 | 720 | 517 | 384 |
| Replay | 0.40 strict | 99.358% | 913/1500 | 1203 | 906 | 290 |

[Method / 方法](benchmarks/clean40.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#table-text-and-review)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/validation39-en-mobile.svg">
  <img src="benchmarks/validation39-en.svg" width="100%" alt="English accuracy including symbols · 0.37 94.33% → 0.38 94.43%">
</picture>

0.39 tests the unchanged 0.38 reader on 300 original PDF and web crops and 200 newly typeset layouts. Extra HTML tags count as errors.

[Breakdown, speed and limitations](benchmarks/validation39.md) · [Earlier results](#ocr-comparison)

### 0.39 · Frozen-reader evaluation

Each of the 500 English regions appears at three sizes. Character counts weight the scores. Timings use 150 prespecified images with rotating execution order and no reused calls.

| Reader | With symbols | Alphanumeric | Exact / 1,500 | Median ms | P95 ms |
|---|---:|---:|---:|---:|---:|
| GLM-OCR direct | 85.264% | 90.534% | 588 | 166.3 | 407.6 |
| Qwen3-VL-2B direct | 76.626% | 77.959% | 215 | 328.3 | 636.6 |
| GLM 2× + border | 92.035% | 95.970% | 984 | 250.4 | 490.9 |
| 0.37 smart | 94.329% | 97.286% | 885 | 262.2 | 673.9 |
| 0.38 smart | 94.428% | 97.403% | 883 | 266.7 | 669.1 |

[Methods / 方法](benchmarks/validation39.md) · [Counts / 计数](benchmarks/validation39.json)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/order38-en-mobile.svg">
  <img src="benchmarks/order38-en.svg" width="100%" alt="Symbol-inclusive accuracy · 0.37 94.83% → 0.38 99.36%">
</picture>

0.38 looks below spanning headings for a column break and preserves raw readings behind table previews. Verify critical numbers against the image. On 96 images, the first run scored 99.22% and the rerun with improved formula handling scored 99.36%. Both versions scored 99.79% on 48 additional table images.

[Methods and limitations](benchmarks/order38.md) · [Past comparisons](#ocr-comparison)

### 0.38 · Column order and table symbols

The primary score ignores whitespace only. The earlier alphanumeric score appears separately. The new set has 12 two-column pages, eight tables, four literal examples and eight Git manual excerpts.

| Reading | With symbols | Alphanumeric | Edits incl. symbols | Calls | Seconds |
|---|---:|---:|---:|---:|---:|
| GLM-OCR direct | 93.797% | 94.999% | 1188 | 96 | 16.58 |
| Qwen3-VL direct | 85.161% | 90.589% | 2842 | 96 | 31.46 |
| 0.35 whole | 93.578% | 95.501% | 1230 | 96 | 28.16 |
| 0.37 smart | 94.831% | 96.800% | 990 | 208 | 31.98 |
| 0.38 smart | 99.358% | 99.900% | 123 | 280 | 34.34 |

[Method / 方法](benchmarks/order38.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/select37-en-mobile.svg">
  <img src="benchmarks/select37-en.svg" width="100%" alt="Held-out whole, split and selective readings · 93.609% / 94.408% / 97.870%">
</picture>

Smart mode looks for parallel columns and usually reads other pages as one image. Use full segmentation for region details. Results vary by engine and layout.

[Methods and limits](benchmarks/select37.md) · [Results by size](#ocr-comparison)

### 0.37 · Selective page splitting

Two local models were available to each policy. Execution order rotated across images, with one warm run per policy and image. Each cohort has its own denominator.

| Set | Images | Whole | Split | Smart | Split → smart time |
|---|---:|---:|---:|---:|---:|
| Held out | 48 | 93.609% | 94.408% | 97.870% | 16.56 s → 16.62 s |
| Tuning | 81 | 95.906% | 97.579% | 99.983% | 40.67 s → 33.40 s |
| Regression | 99 | 99.810% | 99.913% | 100.000% | 66.02 s → 52.68 s |

<details><summary>Compare sizes</summary>

| Set | Size | Whole | Split | Smart | Images split by smart mode |
|---|---:|---:|---:|---:|---:|
| Held out | 100% | 92.696% | 94.237% | 97.261% | 7 |
| Held out | 75% | 92.696% | 94.522% | 97.261% | 6 |
| Held out | 50% | 95.435% | 94.465% | 99.087% | 6 |
| Tuning | 100% | 96.261% | 96.344% | 99.983% | 12 |
| Tuning | 75% | 95.197% | 98.321% | 99.983% | 12 |
| Tuning | 50% | 96.261% | 98.072% | 99.983% | 12 |
| Regression | 100% | 99.950% | 99.740% | 100.000% | 8 |
| Regression | 75% | 99.876% | 100.000% | 100.000% | 8 |
| Regression | 50% | 99.604% | 100.000% | 100.000% | 8 |

</details>

[Method / 方法](benchmarks/select37.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/mixed36-en-mobile.svg">
  <img src="benchmarks/mixed36-en.svg" width="100%" alt="Whole vs segmented alphanumeric accuracy · 99.810% → 99.913%">
</picture>

Segmentation helped on two-column layouts. Two real document crops regressed. Single-crop defaults are unchanged. Verify measurements against the source.

[Method and limits](benchmarks/mixed36.md) · [Scores by size and task](#ocr-comparison)

### 0.36 · Mixed pages

Native and 2× are direct controls. Both review paths have the same readers available. The headline ignores case, whitespace and punctuation.

| Size | Whole | Split | Better | Worse |
|---|---:|---:|---:|---:|
| 100% | 99.950% | 99.740% | 1 | 2 |
| 75% | 99.876% | 100.000% | 2 | 0 |
| 50% | 99.604% | 100.000% | 4 | 0 |
| All | 99.810% | 99.913% | 7 | 2 |

<details><summary>Six fixed readers by size</summary>

| Size | Reader | Native | 2× only | Whole | Split |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 99.926% | 99.913% | 97.536% | 99.690% |
| 100% | Tesseract.js | 84.883% | 84.920% | 84.871% | 89.662% |
| 100% | PaddleOCR-VL-1.8 | 94.664% | 95.704% | 96.620% | 98.007% |
| 100% | PP-OCRv5 | 89.006% | 88.672% | 88.783% | 97.351% |
| 100% | Windows OCR | 82.555% | 83.199% | 83.199% | 87.495% |
| 100% | Qwen3-VL-2B | 98.378% | 98.217% | 99.047% | 100.000% |
| 75% | GLM-OCR | 94.354% | 99.963% | 99.876% | 99.950% |
| 75% | Tesseract.js | 82.246% | 84.747% | 84.115% | 89.352% |
| 75% | PaddleOCR-VL-1.8 | 96.261% | 96.397% | 95.072% | 97.685% |
| 75% | PP-OCRv5 | 89.068% | 89.154% | 89.142% | 97.276% |
| 75% | Windows OCR | 83.249% | 83.793% | 83.781% | 87.656% |
| 75% | Qwen3-VL-2B | 57.707% | 100.000% | 100.000% | 100.000% |
| 50% | GLM-OCR | 85.353% | 99.678% | 99.604% | 99.950% |
| 50% | Tesseract.js | 49.239% | 82.394% | 81.231% | 83.212% |
| 50% | PaddleOCR-VL-1.8 | 94.763% | 95.258% | 92.460% | 97.747% |
| 50% | PP-OCRv5 | 85.688% | 88.758% | 88.758% | 96.855% |
| 50% | Windows OCR | 27.882% | 71.970% | 71.475% | 73.406% |
| 50% | Qwen3-VL-2B | 88.052% | 99.629% | 99.740% | 99.814% |
| All | GLM-OCR | 93.211% | 99.851% | 99.005% | 99.864% |
| All | Tesseract.js | 72.122% | 84.020% | 83.406% | 87.409% |
| All | PaddleOCR-VL-1.8 | 95.229% | 95.786% | 94.718% | 97.813% |
| All | PP-OCRv5 | 87.920% | 88.861% | 88.894% | 97.161% |
| All | Windows OCR | 64.562% | 79.654% | 79.485% | 82.853% |
| All | Qwen3-VL-2B | 81.379% | 99.282% | 99.596% | 99.938% |

</details>

[Method and limits](benchmarks/mixed36.md) · [Usage](skills/ocr-context-corrector/references/mixed-page.md)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/auto35-en-mobile.svg">
  <img src="benchmarks/auto35-en.svg" width="100%" alt="English prose · characters 99.962% / English tables · characters 99.693% / Numbers &amp; symbols · exact fields 97.07%">
</picture>

Adaptive routing matched the highest fixed-engine score on each of these three sets. It selected GLM-OCR and Qwen. Local table review depends on detecting column structure.

[Scores by size and timing](#ocr-comparison) · [Method and limits](benchmarks/auto35.md)

### 0.35 · Adaptive vs fixed engines

We gave the same router six readers, two readers or one fixed reader. It received pixels only. Prose and tables count alphanumeric characters. Numeric fields require an exact match.

| Configuration | Prose | Tables | Numeric | 36 crops |
|---|---:|---:|---:|---:|
| All six available | 99.962% | 99.693% | 97.07% | — |
| GLM + Qwen | 99.962% | 99.693% | 97.07% | 6.08 s |
| GLM-OCR | 99.962% | 99.693% | 77.29% | 5.42 s |
| Tesseract.js | 99.589% | 94.379% | 57.14% | — |
| PaddleOCR-VL-1.8 | 99.797% | 98.128% | 75.95% | — |
| PP-OCRv5 | 99.901% | 97.401% | 84.25% | — |
| Windows OCR | 98.016% | 88.499% | 40.78% | — |
| Qwen3-VL-2B | 99.952% | 99.665% | 97.07% | 8.53 s |

Three configurations were timed live with 12 crops per task. Times are median batch seconds over three warm runs. All-six and GLM + Qwen produced identical previews in replay.

<details><summary>0.35 scores by size</summary>

| Size | Configuration | Prose | Tables | Numeric |
|---|---|---:|---:|---:|
| 100% | Adaptive | 99.960% | 99.617% | 98.90% |
| 100% | GLM-OCR | 99.960% | 99.617% | 73.99% |
| 100% | Tesseract.js | 99.976% | 96.024% | 65.20% |
| 100% | PaddleOCR-VL-1.8 | 99.557% | 98.216% | 76.92% |
| 100% | PP-OCRv5 | 99.931% | 97.892% | 88.64% |
| 100% | Windows OCR | 99.751% | 97.066% | 49.08% |
| 100% | Qwen3-VL-2B | 99.974% | 99.892% | 98.90% |
| 75% | Adaptive | 99.961% | 99.832% | 98.90% |
| 75% | GLM-OCR | 99.961% | 99.832% | 78.02% |
| 75% | Tesseract.js | 99.953% | 95.257% | 63.37% |
| 75% | PaddleOCR-VL-1.8 | 99.933% | 98.467% | 75.82% |
| 75% | PP-OCRv5 | 99.912% | 98.012% | 86.45% |
| 75% | Windows OCR | 99.383% | 94.467% | 46.15% |
| 75% | Qwen3-VL-2B | 99.966% | 99.844% | 98.90% |
| 50% | Adaptive | 99.965% | 99.629% | 93.41% |
| 50% | GLM-OCR | 99.965% | 99.629% | 79.85% |
| 50% | Tesseract.js | 98.838% | 91.856% | 42.86% |
| 50% | PaddleOCR-VL-1.8 | 99.902% | 97.701% | 75.09% |
| 50% | PP-OCRv5 | 99.859% | 96.299% | 77.66% |
| 50% | Windows OCR | 94.914% | 73.964% | 27.11% |
| 50% | Qwen3-VL-2B | 99.917% | 99.257% | 93.41% |

</details>

[Method / 方法](benchmarks/auto35.md) · [Python / CLI](skills/ocr-context-corrector/references/adaptive.md)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/six34-en-mobile.svg">
  <img src="benchmarks/six34-en.svg" width="100%" alt="English prose · alphanumeric accuracy · GLM-OCR 99.962%, Tesseract.js 99.785%, PaddleOCR-VL-1.8 99.956%, PP-OCRv5 99.899%, Windows OCR 93.380%, Qwen3-VL-2B 99.952% / English tables · alphanumeric accuracy · GLM-OCR 99.693%, Tesseract.js 94.379%, PaddleOCR-VL-1.8 98.128%, PP-OCRv5 97.401%, Windows OCR 88.499%, Qwen3-VL-2B 99.665% / Numbers &amp; symbols · exact field match · GLM-OCR 77.29%, Tesseract.js 57.14%, PaddleOCR-VL-1.8 75.95%, PP-OCRv5 84.25%, Windows OCR 40.78%, Qwen3-VL-2B 97.07%">
</picture>

Prose and tables score letters and digits. Numeric fields must match in full. Windows OCR returned empty readings on every native numeric crop. Adding only a white border produced 644 nonempty readings and 236 exact matches.

[Results by size](#ocr-comparison) · [Study design](benchmarks/six34.md)

### 0.34 · Six engines on matched crops

Native reads the crop at the indicated size. Bicubic 2× doubles each dimension. Padding adds 32 white pixels per edge. For tables and values, the last column starts with padded 2× and uses the same engine. Pending alternatives earn no credit.

Prose reuses 0.24 after excluding 100 UI samples. Each size has 94,848 letters and digits. Auto may use the native frame. Windows and Tesseract.js Auto may call a Paddle line reader. Tables have 8,350 alphanumeric characters per size. Numeric results require exact case, symbols and internal spaces across 273 fields per size.

<details>
<summary>English prose · alphanumeric accuracy · 0.24 · 400 passages · 1,200 crops</summary>

| Size | Engine | Native | 2× only | Padded 2× | Auto |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 99.963% | 99.958% | 99.960% | 99.960% |
| 100% | Tesseract.js | 99.968% | 99.978% | 99.976% | 99.968% |
| 100% | PaddleOCR-VL-1.8 | 99.929% | 99.934% | 99.557% | 99.957% |
| 100% | PP-OCRv5 | 99.930% | 99.930% | 99.931% | 99.930% |
| 100% | Windows OCR | 99.754% | 99.755% | 99.751% | 99.779% |
| 100% | Qwen3-VL-2B | 97.660% | 99.958% | 99.974% | 99.974% |
| 75% | GLM-OCR | 99.939% | 99.964% | 99.961% | 99.961% |
| 75% | Tesseract.js | 99.725% | 99.950% | 99.953% | 99.735% |
| 75% | PaddleOCR-VL-1.8 | 99.946% | 99.922% | 99.933% | 99.974% |
| 75% | PP-OCRv5 | 93.544% | 99.919% | 99.912% | 99.909% |
| 75% | Windows OCR | 98.445% | 99.305% | 99.383% | 98.534% |
| 75% | Qwen3-VL-2B | 87.290% | 99.967% | 99.966% | 99.966% |
| 50% | GLM-OCR | 90.828% | 99.956% | 99.965% | 99.965% |
| 50% | Tesseract.js | 81.220% | 99.086% | 98.838% | 99.651% |
| 50% | PaddleOCR-VL-1.8 | 99.937% | 99.942% | 99.902% | 99.937% |
| 50% | PP-OCRv5 | 92.383% | 99.862% | 99.859% | 99.859% |
| 50% | Windows OCR | 22.048% | 93.976% | 94.914% | 81.827% |
| 50% | Qwen3-VL-2B | 49.632% | 98.695% | 99.917% | 99.917% |
| All | GLM-OCR | 96.910% | 99.959% | 99.962% | 99.962% |
| All | Tesseract.js | 93.638% | 99.671% | 99.589% | 99.785% |
| All | PaddleOCR-VL-1.8 | 99.937% | 99.933% | 99.797% | 99.956% |
| All | PP-OCRv5 | 95.286% | 99.904% | 99.901% | 99.899% |
| All | Windows OCR | 73.416% | 97.679% | 98.016% | 93.380% |
| All | Qwen3-VL-2B | 78.194% | 99.540% | 99.952% | 99.952% |

</details>

<details>
<summary>English tables · alphanumeric accuracy · 0.34 · 119 rows · 357 crops</summary>

| Size | Engine | Native | 2× only | Padded 2× | Smart retries |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 99.102% | 99.341% | 99.389% | 99.617% |
| 100% | Tesseract.js | 95.341% | 95.772% | 94.970% | 96.024% |
| 100% | PaddleOCR-VL-1.8 | 98.287% | 98.539% | 97.880% | 98.216% |
| 100% | PP-OCRv5 | 96.838% | 96.204% | 96.383% | 97.892% |
| 100% | Windows OCR | 64.623% | 98.060% | 95.006% | 97.066% |
| 100% | Qwen3-VL-2B | 98.527% | 99.796% | 99.677% | 99.892% |
| 75% | GLM-OCR | 98.623% | 99.401% | 99.617% | 99.832% |
| 75% | Tesseract.js | 94.671% | 95.078% | 94.096% | 95.257% |
| 75% | PaddleOCR-VL-1.8 | 98.719% | 98.707% | 98.120% | 98.467% |
| 75% | PP-OCRv5 | 97.341% | 96.431% | 96.503% | 98.012% |
| 75% | Windows OCR | 49.880% | 94.802% | 93.018% | 94.467% |
| 75% | Qwen3-VL-2B | 97.389% | 99.365% | 99.629% | 99.844% |
| 50% | GLM-OCR | 92.838% | 98.503% | 99.198% | 99.629% |
| 50% | Tesseract.js | 66.994% | 92.443% | 90.994% | 91.856% |
| 50% | PaddleOCR-VL-1.8 | 97.329% | 97.593% | 97.365% | 97.701% |
| 50% | PP-OCRv5 | 85.820% | 96.084% | 95.174% | 96.299% |
| 50% | Windows OCR | 10.539% | 56.551% | 73.964% | 73.964% |
| 50% | Qwen3-VL-2B | 68.263% | 97.329% | 99.257% | 99.257% |
| All | GLM-OCR | 96.854% | 99.082% | 99.401% | 99.693% |
| All | Tesseract.js | 85.669% | 94.431% | 93.353% | 94.379% |
| All | PaddleOCR-VL-1.8 | 98.112% | 98.279% | 97.788% | 98.128% |
| All | PP-OCRv5 | 93.333% | 96.240% | 96.020% | 97.401% |
| All | Windows OCR | 41.681% | 83.138% | 87.329% | 88.499% |
| All | Qwen3-VL-2B | 88.060% | 98.830% | 99.521% | 99.665% |

</details>

<details>
<summary>Numbers & symbols · exact field match · 0.34 · 273 fields · 819 crops</summary>

| Size | Engine | Native | 2× only | Padded 2× | Preview |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 67.40% | 65.57% | 57.51% | 73.99% |
| 100% | Tesseract.js | 58.24% | 65.20% | 65.20% | 65.20% |
| 100% | PaddleOCR-VL-1.8 | 77.66% | 78.02% | 76.92% | 76.92% |
| 100% | PP-OCRv5 | 87.55% | 89.38% | 88.64% | 88.64% |
| 100% | Windows OCR | 0.00% | 49.08% | 49.08% | 49.08% |
| 100% | Qwen3-VL-2B | 94.51% | 98.17% | 98.90% | 98.90% |
| 75% | GLM-OCR | 67.77% | 58.24% | 61.90% | 78.02% |
| 75% | Tesseract.js | 31.87% | 63.37% | 63.37% | 63.37% |
| 75% | PaddleOCR-VL-1.8 | 77.29% | 77.66% | 75.82% | 75.82% |
| 75% | PP-OCRv5 | 83.52% | 87.18% | 86.45% | 86.45% |
| 75% | Windows OCR | 0.00% | 32.97% | 46.15% | 46.15% |
| 75% | Qwen3-VL-2B | 95.60% | 95.60% | 98.90% | 98.90% |
| 50% | GLM-OCR | 66.67% | 65.93% | 67.03% | 79.85% |
| 50% | Tesseract.js | 9.89% | 42.49% | 42.86% | 42.86% |
| 50% | PaddleOCR-VL-1.8 | 75.46% | 75.46% | 75.09% | 75.09% |
| 50% | PP-OCRv5 | 69.23% | 80.22% | 77.66% | 77.66% |
| 50% | Windows OCR | 0.00% | 0.00% | 27.11% | 27.11% |
| 50% | Qwen3-VL-2B | 93.41% | 92.67% | 93.41% | 93.41% |
| All | GLM-OCR | 67.28% | 63.25% | 62.15% | 77.29% |
| All | Tesseract.js | 33.33% | 57.02% | 57.14% | 57.14% |
| All | PaddleOCR-VL-1.8 | 76.80% | 77.05% | 75.95% | 75.95% |
| All | PP-OCRv5 | 80.10% | 85.59% | 84.25% | 84.25% |
| All | Windows OCR | 0.00% | 27.35% | 40.78% | 40.78% |
| All | Qwen3-VL-2B | 94.51% | 95.48% | 97.07% | 97.07% |

</details>


### 0.33 · Two-engine numeric review

A separate batch of 360 numeric crops tests what a second engine flags. Here a mismatch must survive removal of whitespace. Case, symbols and digits still count. Cross-checking leaves the primary text unchanged.

| Primary | Errors | Flagged before | Flagged after | Added false alerts | Still missed |
|---|---:|---:|---:|---:|---:|
| Tesseract.js | 138 | 111 | 122 | 0 | 16 |
| GLM-OCR | 45 | 33 | 33 | 10 | 12 |

[Method / 方法](benchmarks/cross33.md) · [Python / Skill](skills/ocr-context-corrector/references/cross.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/values32-en-mobile.svg">
  <img src="benchmarks/values32-en.svg" width="100%" alt="Exact field matches · GLM-OCR 67.28% / 62.15% / 77.29% · Tesseract.js 33.33% / 57.14% / 57.14%">
</picture>

Value mode preserves the first reading. GLM-OCR gained 124 exact matches from rendering formula notation. Tesseract.js tied its enlarged baseline. Repeated readings can miss the same sign or decimal point.

[Method and missed errors](benchmarks/values32.md) · [Earlier comparisons](#ocr-comparison)

### 0.32 · Exact numeric field matches

| Engine | Size | Native | 0.31 padded 2× | 0.32 preview | Exact fields |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 67.40% | 57.51% | 73.99% | 202 / 273 |
| GLM-OCR | 75% | 67.77% | 61.90% | 78.02% | 213 / 273 |
| GLM-OCR | 50% | 66.67% | 67.03% | 79.85% | 218 / 273 |
| GLM-OCR | All | 67.28% | 62.15% | 77.29% | 633 / 819 |
| Tesseract.js | 100% | 58.24% | 65.20% | 65.20% | 178 / 273 |
| Tesseract.js | 75% | 31.87% | 63.37% | 63.37% | 173 / 273 |
| Tesseract.js | 50% | 9.89% | 42.86% | 42.86% | 117 / 273 |
| Tesseract.js | All | 33.33% | 57.14% | 57.14% | 468 / 819 |

The three sizes repeat content. Among 99 SQLite cell crops, GLM-OCR matched 99 and Tesseract.js matched 97. The two correct alternatives remained pending.

[Method / 方法](benchmarks/values32.md) · [Python / Skill](skills/ocr-context-corrector/references/values.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/schedule31-en-mobile.svg">
  <img src="benchmarks/schedule31-en.svg" width="100%" alt="Native, enlarged, full and smart retries · GLM-OCR 96.854% / 99.401% / 99.693% / 99.693% · Tesseract.js 85.669% / 93.353% / 94.379% / 94.379%">
</picture>

Smart and full retries returned identical text on all 357 new images. Use full retries when you need individual cell readings or want to minimize missed omissions.

[Method and timing](benchmarks/schedule31.md) · [Earlier results](#ocr-comparison)

### 0.31 · Selective table retries

| Engine | Size | Native | 0.29 padded 2× | 0.30 full | 0.31 smart | Extra calls |
|---|---|---:|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.102% | 99.389% | 99.617% | 99.617% | 54 → 25 |
| GLM-OCR | 75% | 98.623% | 99.617% | 99.832% | 99.832% | 56 → 27 |
| GLM-OCR | 50% | 92.838% | 99.198% | 99.629% | 99.629% | 24 → 15 |
| GLM-OCR | All | 96.854% | 99.401% | 99.693% | 99.693% | 134 → 67 |
| Tesseract.js | 100% | 95.341% | 94.970% | 96.024% | 96.024% | 81 → 59 |
| Tesseract.js | 75% | 94.671% | 94.096% | 95.257% | 95.257% | 73 → 53 |
| Tesseract.js | 50% | 66.994% | 90.994% | 91.856% | 91.856% | 42 → 37 |
| Tesseract.js | All | 85.669% | 93.353% | 94.379% | 94.379% | 196 → 149 |

A separate timing run used 61 full-size crops. Times are median batch seconds across three rotating runs.

| Engine | Padded 2× | Full | Smart | Saved vs full | Overhead vs 2× |
|---|---:|---:|---:|---:|---:|
| GLM-OCR | 12.51 | 22.09 | 13.57 | 38.6% | +8.5% |
| Tesseract.js | 7.24 | 10.55 | 8.17 | 22.5% | +12.9% |

[Method / 方法](benchmarks/schedule31.md) · [Python / Skill](skills/ocr-context-corrector/references/cells.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/cells30-en-mobile.svg">
  <img src="benchmarks/cells30-en.svg" width="100%" alt="Native OCR, padded 2×, cell retries · GLM-OCR 97.053% / 99.234% / 99.706% · Tesseract.js 84.963% / 92.822% / 93.808%">
</picture>

Of 91 held-out rows, 5 benefited with GLM-OCR and 10 with Tesseract.js. Some rows share pages with development examples. Cell retries are optional. Verify each changed preview.

[Method and timing](benchmarks/cells30.md) · [Earlier comparisons](#ocr-comparison)

### 0.30 · Local table retries

| Engine | Size | Native | 0.29 padded 2× | 0.30 cells | Gain (pp) |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.047% | 99.384% | 99.706% | +0.322 |
| GLM-OCR | 75% | 98.571% | 99.468% | 99.720% | +0.252 |
| GLM-OCR | 50% | 93.542% | 98.851% | 99.692% | +0.841 |
| GLM-OCR | All | 97.053% | 99.234% | 99.706% | +0.472 |
| Tesseract.js | 100% | 94.382% | 93.864% | 94.746% | +0.883 |
| Tesseract.js | 75% | 94.088% | 93.584% | 95.209% | +1.625 |
| Tesseract.js | 50% | 66.419% | 91.020% | 91.468% | +0.448 |
| Tesseract.js | All | 84.963% | 92.822% | 93.808% | +0.985 |

Each size contains 7,138 alphanumeric characters. Both versions share the enlarged reading. Scores exclude later cleanup. On 37 full-size crops, elapsed time rose to 1.98× and 1.49× respectively.

[Method / 方法](benchmarks/cells30.md) · [Python / Skill](skills/ocr-context-corrector/references/cells.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/field29-en-mobile.svg">
  <img src="benchmarks/field29-en.svg" width="100%" alt="Native, padded 2×, 0.28 cold, 0.29 after review · GLM-OCR 94.099% / 99.890% / 99.890% / 99.890% · Tesseract.js 74.488% / 96.688% / 96.698% / 96.698%">
</picture>

Feedback did not improve automatic accuracy on new pages. Tesseract.js flagged six occurrences of one recurring error for a person to verify.

[Study design](benchmarks/field29.md) · [Earlier comparisons](#ocr-comparison)

### 0.29 · Feedback across pages

| Engine | Size | Native | Padded 2× | 0.28 cold | 0.29 after review |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 98.957% | 99.865% | 99.865% | 99.865% |
| GLM-OCR | 75% | 98.079% | 99.865% | 99.865% | 99.865% |
| GLM-OCR | 50% | 85.262% | 99.940% | 99.940% | 99.940% |
| GLM-OCR | All | 94.099% | 99.890% | 99.890% | 99.890% |
| Tesseract.js | 100% | 98.154% | 98.327% | 98.327% | 98.327% |
| Tesseract.js | 75% | 90.192% | 98.387% | 98.394% | 98.394% |
| Tesseract.js | 50% | 35.119% | 93.351% | 93.374% | 93.374% |
| Tesseract.js | All | 74.488% | 96.688% | 96.698% | 96.698% |

Both final columns use padded 2× inputs, project review and general cleanup. The simulated review budget was 20 per engine. GLM-OCR supplied 16 candidates. Versions tied at matched budgets. Each size contains 13,326 alphanumeric characters.

[Method / 实验方法](benchmarks/field29.md) · [Python / Skill](skills/ocr-context-corrector/references/plan.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/queue28-en-mobile.svg">
  <img src="benchmarks/queue28-en.svg" width="100%" alt="Useful proposals per review budget · 2.83 / 3.57 / 8.53">
</picture>

With one size per panel, the first 20 checks found 8.53 useful suggestions on average, up from 2.13 in input order. Ranking leaves OCR text unchanged. Pooled batches repeat the same content at three sizes.

[Method and limits](benchmarks/queue28.md) · [OCR accuracy](#ocr-comparison)

### 0.28 · Review order

Each of 30 draws selects one size per new panel, equally split across sizes. Counts are mean exact fixes available for a shared budget across two engines.

| Checks | Input order | Random expectation | Ranked |
|---:|---:|---:|---:|
| 5 | 0.33 | 0.42 | 2.83 |
| 10 | 0.33 | 0.84 | 3.57 |
| 20 | 2.13 | 1.69 | 8.53 |

| New panels | Padded 2× | 0.27 precision | 0.28 before confirmation |
|---|---:|---:|---:|
| GLM-OCR | 99.872% | 99.872% | 99.872% |
| Tesseract.js | 97.536% | 97.599% | 97.599% |

The new trial used only enlarged, padded images, with 60,273 alphanumeric characters per engine. The earlier study below includes native OCR.

[Method / 实验方法](benchmarks/queue28.md) · [Python / Skill](skills/ocr-context-corrector/references/queue.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/precision27-en-mobile.svg">
  <img src="benchmarks/precision27-en.svg" width="100%" alt="Native, 2× padded, 0.26, 0.27 precision · GLM-OCR 88.965% / 99.857% / 99.776% / 99.857% · Tesseract.js 73.115% / 98.349% / 98.324% / 98.385%">
</picture>

On this synthetic set, precision mode prevented 78 false changes and withheld 12 useful ones. It tied enlarged GLM-OCR and improved on enlarged Tesseract.js only at half size.

[Study design](benchmarks/precision27.md) · [Earlier comparisons](#ocr-comparison)

### 0.27 · Name collisions and false edits

| Engine | Size | Native | 2× padded | 0.26 | 0.27 precision |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.838% | 99.987% | 99.895% | 99.987% |
| GLM-OCR | 75% | 98.887% | 99.987% | 99.895% | 99.987% |
| GLM-OCR | 50% | 68.170% | 99.597% | 99.540% | 99.597% |
| GLM-OCR | All | 88.965% | 99.857% | 99.776% | 99.857% |
| Tesseract.js | 100% | 99.877% | 99.956% | 99.873% | 99.956% |
| Tesseract.js | 75% | 98.369% | 99.790% | 99.706% | 99.790% |
| Tesseract.js | 50% | 21.099% | 95.301% | 95.393% | 95.410% |
| Tesseract.js | All | 73.115% | 98.349% | 98.324% | 98.385% |

Each size contains 22,812 letters and digits. Both versions use the same padded 2× readings and simulated corrections. Scores cover project review alone. Older charts use different samples. Compare versions within a table.

[Method / 实验方法](benchmarks/precision27.md) · [Python / Skill](skills/ocr-context-corrector/references/precision.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/transfer26-en-mobile.svg">
  <img src="benchmarks/transfer26-en.svg" width="100%" alt="2× OCR, 0.25, 0.26 and 0.26 with 24 extra keeps · GLM-OCR 99.910% / 99.586% / 99.765% / 99.919% · Tesseract.js 96.035% / 95.971% / 96.005% / 96.138%">
</picture>

With corrections alone, 0.26 beat 0.25 on these confusable names but trailed 2× OCR overall. Simulated keep feedback put both engines slightly ahead overall. Both lost accuracy at full size.

[Study design](benchmarks/transfer26.md) · [Native and enlarged readings](#ocr-comparison)

### 0.26 · New and confusable names

| Engine | Size | Native | 2× padded | 0.25 | Context only | 0.26 transfer | +24 keeps |
|---|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.878% | 99.996% | 99.664% | 99.839% | 99.830% | 99.987% |
| GLM-OCR | 75% | 98.875% | 99.983% | 99.651% | 99.826% | 99.821% | 99.978% |
| GLM-OCR | 50% | 69.732% | 99.751% | 99.442% | 99.608% | 99.642% | 99.791% |
| GLM-OCR | All | 89.495% | 99.910% | 99.586% | 99.757% | 99.765% | 99.919% |
| Tesseract.js | 100% | 99.690% | 99.926% | 99.560% | 99.730% | 99.730% | 99.900% |
| Tesseract.js | 75% | 95.845% | 97.907% | 97.772% | 97.711% | 97.750% | 97.920% |
| Tesseract.js | 50% | 16.141% | 90.273% | 90.582% | 90.329% | 90.534% | 90.595% |
| Tesseract.js | All | 70.559% | 96.035% | 95.971% | 95.923% | 96.005% | 96.138% |

Each size has 22,935 letters and digits. Learning columns use enlarged, padded OCR and score the project stage alone. Neither engine improved on unseen names outside the catalog.

[Method / 实验方法](benchmarks/transfer26.md) · [Python / Skill](skills/ocr-context-corrector/references/contextual.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/learning-en-mobile.svg">
  <img src="benchmarks/learning-en.svg" width="100%" alt="Alphanumeric accuracy for the input, legacy learning and guarded learning. natural GLM-OCR 99.997% / 99.969% / 99.997% natural Tesseract.js 99.473% / 99.458% / 99.475% cards GLM-OCR 99.941% / 99.694% / 99.957% cards Tesseract.js 90.243% / 90.757% / 90.502% check GLM-OCR 99.862% / 96.872% / 99.822% check Tesseract.js 89.207% / 87.334% / 89.353%">
</picture>

[Feedback study and limits](benchmarks/learning.md) · [Six-engine comparison](#ocr-comparison)

### 0.25 · Feedback replay

| Source | Engine | Labels | Raw | 2× + pad | Glossary | Feedback | Combined | Guarded |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Prose | GLM-OCR | 61 | 96.4517% | 99.9972% | 99.9915% | 99.9602% | 99.9687% | 99.9972% |
| Prose | Tesseract.js | 500 | 93.0768% | 99.4734% | 99.4715% | 99.4601% | 99.4582% | 99.4752% |
| Names | GLM-OCR | 500 | 87.6651% | 99.9405% | 99.3566% | 99.9581% | 99.6945% | 99.9567% |
| Names | Tesseract.js | 500 | 72.3576% | 90.2429% | 90.4565% | 90.4997% | 90.7566% | 90.5025% |

All but Raw use the same resized image. The last four add text processing. The guard is opt-in. [Read the method and challenge results](benchmarks/learning.md).

### 0.24 · Earlier independent comparison

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/independent-en-mobile.svg">
  <img src="benchmarks/independent-en.svg" width="100%" alt="500 passages per scale. Alphanumeric accuracy on original, 2×, 2× with border and automatic review. 100% · PP-OCRv5 99.934% / 99.934% / 99.935% / 99.934% · Windows OCR 99.007% / 99.769% / 99.765% / 99.790% · Tesseract.js 99.968% / 99.975% / 99.974% / 99.968% · GLM-OCR 99.964% / 99.960% / 99.962% / 99.962% · Qwen3-VL-2B 97.753% / 99.959% / 99.975% / 99.975% · PaddleOCR-VL-1.8 99.934% / 99.938% / 99.586% / 99.960% · Accurate 99.962% 75% · PP-OCRv5 93.951% / 99.923% / 99.917% / 99.909% · Windows OCR 94.346% / 98.579% / 99.416% / 98.589% · Tesseract.js 99.653% / 99.949% / 99.951% / 99.717% · GLM-OCR 99.928% / 99.965% / 99.964% / 99.964% · Qwen3-VL-2B 88.011% / 99.968% / 99.968% / 99.968% · PaddleOCR-VL-1.8 99.950% / 99.927% / 99.937% / 99.975% · Accurate 99.964% 50% · PP-OCRv5 92.746% / 99.818% / 99.818% / 99.807% · Windows OCR 20.629% / 90.192% / 91.366% / 82.874% · Tesseract.js 79.873% / 98.818% / 98.587% / 99.210% · GLM-OCR 91.115% / 99.957% / 99.967% / 99.967% · Qwen3-VL-2B 50.898% / 98.632% / 99.920% / 99.920% · PaddleOCR-VL-1.8 99.693% / 99.799% / 99.907% / 99.693% · Accurate 99.967%">
</picture>

**On this test, GLM-OCR with 2× enlargement and a 32 px border matched Accurate on all 1,500 images.** Against 2× enlargement alone, the difference was +0.0036 percentage points, or 11 fewer alphanumeric edits.

[New sources, scoring and limits](benchmarks/independent.md) · [Comparison by size](#ocr-comparison)


We compared the same GLM-OCR weights with and without resizing. Accurate adds English review and cross-checking. The two automatic profiles are separate from a simple 2× resize.

| Scale | GLM raw | 2× only | 2× + pad | Balanced | Accurate | vs raw (pp) | vs 2× (pp) | vs 2× + pad (pp) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100% | 99.964% | 99.960% | 99.962% | 99.962% | 99.962% | −0.003 | +0.002 | +0.000 |
| 75% | 99.928% | 99.965% | 99.964% | 99.964% | 99.964% | +0.036 | −0.002 | +0.000 |
| 50% | 91.115% | 99.957% | 99.967% | 99.967% | 99.967% | +8.853 | +0.011 | +0.000 |
| Overall | 97.002% | 99.961% | 99.964% | 99.964% | 99.964% | +2.962 | +0.004 | +0.000 |

Changes are in percentage points, computed before rounding. [Counts and methods](benchmarks/independent.md).

### 0.23 · Earlier regression set

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/engines-en-mobile.svg">
  <img src="benchmarks/engines-en.svg" width="100%" alt="500 passages. Raw and reviewed alphanumeric accuracy, followed by exact passage counts. 100% · PP-OCRv5 83.751% / 99.917% / 424 · Windows OCR 98.200% / 98.701% / 188 · Tesseract.js 99.704% / 99.713% / 285 · GLM-OCR 99.926% / 99.982% / 486 · Qwen3-VL-2B 76.890% / 99.911% / 449 · PaddleOCR-VL-1.8 98.976% / 99.878% / 467 75% · PP-OCRv5 77.834% / 99.828% / 345 · Windows OCR 96.824% / 97.337% / 60 · Tesseract.js 97.857% / 97.876% / 87 · GLM-OCR 98.959% / 99.986% / 486 · Qwen3-VL-2B 56.187% / 99.866% / 436 · PaddleOCR-VL-1.8 99.425% / 99.881% / 464 50% · PP-OCRv5 67.780% / 99.625% / 250 · Windows OCR 1.455% / 95.454% / 55 · Tesseract.js 40.129% / 95.192% / 14 · GLM-OCR 0.000% / 99.951% / 457 · Qwen3-VL-2B 0.000% / 99.660% / 357 · PaddleOCR-VL-1.8 99.430% / 99.802% / 420 Overall accuracy (higher is better) · 0.20 PP-OCRv5 99.790% · GLM-OCR 99.973% · Qwen3-VL-2B 99.812% · PaddleOCR-VL-1.8 99.853%">
</picture>

**Overall GLM-OCR accuracy** · 99.972% with GLM alone in 0.21 → 99.973% with Accurate checks in 0.22. The chart shows percentage-point changes from PP-OCRv5 in 0.20.

[Routing modes](benchmarks/routing.md) · [Methods and strict scores](benchmarks/vision.md) · [Separate Gemini subset](benchmarks/model-study.md)

**0.23.0a1** · Same readings as 0.22. Accurate flagged 538 images instead of 578 for manual review.

### 0.23 · Review requests and advisories

| Mode | 0.22 review | 0.23 review | Advisory only |
| --- | ---: | ---: | ---: |
| Fast | 0 | 0 | 0 |
| Balanced | 182 | 180 | 2 |
| Accurate | 578 | 538 | 40 |

Output text was unchanged on all 1,500 images. All 40 Accurate advisories matched the reference letters and digits. Twenty still differed under strict scoring. Add --strict-review to retain the prior review threshold. [Evaluation](benchmarks/review.md)

### 0.22 · Routing and formatting

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/routing-en-mobile.svg">
  <img src="benchmarks/routing-en.svg" width="100%" alt="500 passages per scale. Alphanumeric accuracy in 0.21 and 0.22. 100% · Fast 99.9814% / 99.9814% · Balanced 99.9814% / 99.9814% · Accurate 99.9814% / 99.9821% · PaddleOCR-VL 98.9761% / 99.8777% 75% · Fast 99.9864% / 99.9864% · Balanced 99.9864% / 99.9864% · Accurate 99.9864% / 99.9864% · PaddleOCR-VL 99.4251% / 99.8806% 50% · Fast 99.9492% / 99.9492% · Balanced 99.9492% / 99.9499% · Accurate 99.9492% / 99.9507% · PaddleOCR-VL 99.4301% / 99.8019%">
</picture>

[Routing and new samples](benchmarks/routing.md) · [Vision profiles](benchmarks/vision.md) · [Gemini subset](benchmarks/model-study.md)

### Previous release · 0.21.0a1

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/vision-en-mobile.svg">
  <img src="benchmarks/vision-en.svg" width="100%" alt="500 passages. Raw and reviewed alphanumeric accuracy, followed by exact passage counts. 100% · PP-OCRv5 83.751% / 99.917% / 424 · Windows OCR 98.200% / 98.701% / 188 · Tesseract.js 99.704% / 99.713% / 285 · GLM-OCR 99.926% / 99.981% / 485 · Qwen3-VL-2B 76.890% / 99.911% / 449 · PaddleOCR-VL-1.8 98.976% / 98.976% / 413 75% · PP-OCRv5 77.834% / 99.828% / 345 · Windows OCR 96.824% / 97.337% / 60 · Tesseract.js 97.857% / 97.876% / 87 · GLM-OCR 98.959% / 99.986% / 486 · Qwen3-VL-2B 56.187% / 99.866% / 436 · PaddleOCR-VL-1.8 99.425% / 99.425% / 442 50% · PP-OCRv5 67.780% / 99.625% / 250 · Windows OCR 1.455% / 95.454% / 55 · Tesseract.js 40.129% / 95.192% / 14 · GLM-OCR 0.000% / 99.949% / 455 · Qwen3-VL-2B 0.000% / 99.660% / 357 · PaddleOCR-VL-1.8 99.430% / 99.430% / 408 Overall accuracy (higher is better) · 0.20 PP-OCRv5 99.790% · GLM-OCR 99.972% · Qwen3-VL-2B 99.812% · PaddleOCR-VL-1.8 99.277%">
</picture>

**Overall accuracy** · PP-OCRv5 in 0.20 99.790% → GLM-OCR in 0.21 99.972%.

The baseline is PP-OCRv5 with automatic preprocessing and line retries in 0.20.0a1. Choose a new vision profile explicitly. This comparison changes both model and input processing. English spelling review did not further reduce the edit counts on these images.

| Scale | Profile | Raw | Reviewed | Δ vs 0.20 (pp) | Edits | Strict accuracy |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 100% | GLM-OCR | 99.926% | 99.981% | +0.064 | 26 | 99.369% |
| 100% | Qwen3-VL-2B | 76.890% | 99.911% | -0.006 | 125 | 99.628% |
| 100% | PaddleOCR-VL-1.8 | 98.976% | 98.976% | -0.941 | 1,432 | 98.016% |
| 75% | GLM-OCR | 98.959% | 99.986% | +0.158 | 19 | 99.391% |
| 75% | Qwen3-VL-2B | 56.187% | 99.866% | +0.038 | 187 | 99.520% |
| 75% | PaddleOCR-VL-1.8 | 99.425% | 99.425% | -0.403 | 804 | 98.703% |
| 50% | GLM-OCR | 0.000% | 99.949% | +0.325 | 71 | 99.286% |
| 50% | Qwen3-VL-2B | 0.000% | 99.660% | +0.036 | 475 | 99.089% |
| 50% | PaddleOCR-VL-1.8 | 99.430% | 99.430% | -0.194 | 797 | 98.530% |

Strict scoring keeps punctuation and case, ignoring whitespace. This is a regression study of English paragraphs. The first 50 passages informed the presets.

### Previous release · 0.20.0a1

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/ocr-en-mobile.svg">
  <img src="benchmarks/ocr-en.svg" width="100%" alt="500 English passages. Raw, single engine and Paddle retries. 100% · Windows OCR 98.200% / 98.543% / 98.701% · Tesseract.js 99.704% / 99.705% / 99.713% · PaddleOCR 83.751% / 92.510% / 99.917% 75% · Windows OCR 96.824% / 97.031% / 97.337% · Tesseract.js 97.857% / 97.862% / 97.876% · PaddleOCR 77.834% / 97.648% / 99.828% 50% · Windows OCR 1.455% / 60.404% / 95.454% · Tesseract.js 40.129% / 95.067% / 95.192% · PaddleOCR 67.780% / 99.625% / 99.625%">
</picture>

The same 500 English passages at each scale. Each row covers 139,858 letters and digits. Higher is better.

| Scale | Engine | Raw | Prior¹ | Prepared | Single engine | With Paddle retries |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 100% | PaddleOCR | 83.751% | **99.917%** | 92.510% | 92.510% | **99.917%** |
| 100% | Windows OCR | 98.200% | 98.529% | 98.363% | 98.543% | **98.701%** |
| 100% | Tesseract.js | 99.704% | **99.713%** | 99.704% | 99.705% | **99.713%** |
| 75% | PaddleOCR | 77.834% | **99.828%** | 97.523% | 97.648% | **99.828%** |
| 75% | Windows OCR | 96.824% | 97.179% | 96.998% | 97.031% | **97.337%** |
| 75% | Tesseract.js | 97.857% | **97.876%** | 97.857% | 97.862% | **97.876%** |
| 50% | PaddleOCR | 67.780% | **99.625%** | 99.617% | **99.625%** | **99.625%** |
| 50% | Windows OCR | 1.455% | **95.454%** | 60.400% | 60.404% | **95.454%** |
| 50% | Tesseract.js | 40.129% | 41.785% | 95.051% | 95.067% | **95.192%** |

¹ Prior uses 0.19.1a1 auto for PaddleOCR and 0.18.0a1 with line retries for Windows and Tesseract.js. Those two had no 0.19.1 image adapter.

Prepared shows the single engine’s first reading after image selection. The next column adds layout and text review. With Paddle retries, Windows keeps tiny text at its original scale so the reader can recover missing lines. This changes the first pass, too.

These are tightly cropped paragraphs from Python documentation and books. The router was adjusted on this set. Margins affect the raw score. This regression test excludes case, punctuation and spaces. [Method and limitations](benchmarks/README.md) · [Earlier fixed-input tests](benchmarks/results.md)

<details>
<summary>Pilot · 50 passages and a separate Gemini subset</summary>

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/models-en-mobile.svg">
  <img src="benchmarks/models-en.svg" width="100%" alt="50 English passages. Alphanumeric accuracy for raw, fixed 2× plus padding and automatic review. 100% · PP-OCRv5 83.639% / 99.879% / 99.865%. Windows OCR 98.339% / 98.581% / 98.966%. Tesseract.js 99.722% / 99.843% / 99.722%. PaddleOCR-VL-1.8 99.023% / 97.826% / 98.831%. GLM-OCR 99.993% / 99.979% / 100.000%. Qwen3-VL-2B 68.062% / 99.914% / 80.210%.  75% · PP-OCRv5 79.789% / 99.808% / 99.750%. Windows OCR 96.122% / 98.253% / 97.041%. Tesseract.js 96.863% / 99.850% / 96.863%. PaddleOCR-VL-1.8 99.587% / 98.660% / 99.130%. GLM-OCR 98.988% / 99.979% / 99.772%. Qwen3-VL-2B 54.060% / 99.872% / 71.541%.  50% · PP-OCRv5 70.008% / 99.572% / 99.587%. Windows OCR 1.454% / 59.564% / 94.054%. Tesseract.js 40.714% / 94.760% / 95.052%. PaddleOCR-VL-1.8 98.995% / 98.161% / 98.161%. GLM-OCR 0.000% / 99.936% / 99.936%. Qwen3-VL-2B 0.000% / 99.722% / 99.722%. Gemini Neon on 4 passages only, by scale: 100.000% / 100.000% / 100.000%">
</picture>

[Method / 实验方法](benchmarks/model-study.md)

</details>
<!-- ocr-comparison:end -->
