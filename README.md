# Adaptive OCR Corrector

**Your OCR engine reads the page.** Adaptive OCR Corrector can enlarge small print, split columns and ask the engine to reread individual regions. It keeps the original reading so you can check each correction. You can also import text for review.

**1.1.0** · Full edition · Active development has ended · [简体中文](README.zh-CN.md)

**[Download for Windows x64][win]** (32.15 MB, unsigned) · [Python wheel][wheel] · [Source ZIP][source] · [SHA-256][hashes] · [All files][release]

[Windows setup](WINDOWS-START.md) · [Python quickstart](#quickstart) · [Results by size](#results-by-size) · [Correction example](#correction-example) · [Integration](#integration) · [License](#license)

> Use the full edition for batches and multi-column pages. For a screenshot or a few lines of text, try [Adaptive OCR Corrector Lite](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite). [Compare editions](#choose-an-edition)

<picture>
  <source media="(max-width: 620px)" srcset="figures/engines-all-mobile.svg">
  <img width="100%" src="figures/engines-all.svg" alt="Adaptive OCR 1.1.0b22. 48 pages at three sizes. Character scores in order for the engine alone, the same engine after 2× enlargement only, and that engine with Adaptive OCR b22. Windows OCR 64.70%, 78.56%, 98.13% · Tesseract.js 64.33%, 84.02%, 95.65% · GLM-OCR 77.76%, 96.23%, 98.49% · Qwen3-VL-2B 77.73%, 96.15%, 98.36% · PP-OCRv5 83.93%, 84.94%, 98.06% · PaddleOCR-VL-1.8 95.09%, 95.02%, 98.65%.">
</picture>

**Benchmark version.** The chart records the b22 run. Version 1.1.0 retains that recognition pipeline. [Release details](RELEASE.md#what-changed-for-distribution)

Each engine processed the same **144 inputs** in three separate runs. **OCR engine alone** uses the image at the supplied size. **2× enlargement only** doubles its width and height before recognition. **Adaptive OCR b22** starts from the same input and can resize it, split columns, reread regions and review the text.

**2× vs alone** shows the gain or loss from enlargement. **b22 vs 2×** compares the full workflow with enlargement alone. The gap reflects the whole workflow and cannot isolate the effect of a single step. The [48 English pages](#results-by-size) were used during development.

**How much did enlargement help?** For GLM-OCR, 2× enlargement added 18.48 percentage points. The full b22 workflow scored 2.26 percentage points higher than enlargement alone. For Windows OCR, enlargement added 13.86 percentage points. The b22 score exceeded enlargement alone by 19.57 percentage points.

**How many readings were perfect?** Windows OCR matched 9 of 144 inputs exactly on its own and 31 with 2× enlargement. With b22, it reached a character score of 98.13%, but only 41 of 144 readings were exact matches.

<details>
<summary>Character scores and percentage-point differences</summary>

**48 pages at three sizes · 144 inputs per engine.** Sizes are 100%, 75% and 50% of original width and height. Character score = 100 × (1 − edits / 28,956 reference characters). Scoring is case-sensitive and ignores only whitespace. Each engine runs separately on the supplied image, on a 2× enlargement and with the full b22 workflow. Differences use unrounded scores in percentage points (pp). **b22 vs 2×** means the b22 score minus the enlargement score. [Counts](results/b22-paired.csv).

| OCR engine | Alone | 2× only | With b22 | 2× vs alone | b22 vs 2× | b22 vs alone |
|---|---:|---:|---:|---:|---:|---:|
| Windows OCR | 64.70% | 78.56% | 98.13% | +13.86 pp | +19.57 pp | +33.43 pp |
| Tesseract.js | 64.33% | 84.02% | 95.65% | +19.69 pp | +11.63 pp | +31.32 pp |
| GLM-OCR | 77.76% | 96.23% | 98.49% | +18.48 pp | +2.26 pp | +20.73 pp |
| Qwen3-VL-2B | 77.73% | 96.15% | 98.36% | +18.41 pp | +2.22 pp | +20.63 pp |
| PP-OCRv5 | 83.93% | 84.94% | 98.06% | +1.01 pp | +13.12 pp | +14.13 pp |
| PaddleOCR-VL-1.8 | 95.09% | 95.02% | 98.65% | −0.07 pp | +3.63 pp | +3.56 pp |

</details>

<details>
<summary>Exact matches and regressions by engine</summary>

**144 inputs per engine · 48 English pages at 100%, 75% and 50% of their original dimensions.** The first three numeric columns count exact matches out of 144 for the engine alone, 2× enlargement only and the same engine with b22. The final three compare b22 with **the engine alone**. They count how many inputs had fewer errors, the same number of errors or more errors with b22. Only whitespace is ignored. [Paired counts](results/b22-paired.csv).

| OCR engine | Alone | 2× only | With b22 | Fewer errors | Same | More errors |
|---|---:|---:|---:|---:|---:|---:|
| Windows OCR | 9 | 31 | 41 | 118 | 19 | 7 |
| Tesseract.js | 12 | 42 | 70 | 128 | 12 | 4 |
| GLM-OCR | 43 | 65 | 99 | 90 | 48 | 6 |
| Qwen3-VL-2B | 10 | 54 | 93 | 127 | 11 | 6 |
| PP-OCRv5 | 30 | 36 | 68 | 90 | 38 | 16 |
| PaddleOCR-VL-1.8 | 71 | 61 | 113 | 62 | 75 | 7 |

</details>

## Correction example

<picture>
  <source media="(max-width: 620px)" srcset="figures/example-mobile.svg">
  <img width="100%" src="figures/example.svg" alt="Windows OCR on a half-size synthetic JPEG at quality 65. The b21 reading contains “tailed” and “chan9ed-”. The b22 reading matches “failed” and “changed.” This was the only exact match in 48 messages with b22. The b21 filter matched none.">
</picture>

With the b21 filter, Windows OCR read **“tailed”** and `chan9ed-`. With b22, it correctly read **“failed”** and `changed.` This was the **only exact match in 48 synthetic messages** with b22. The b21 filter matched none.

This [separate test](benchmarks/beta22.md) compared two small-text filters on compressed JPEGs. See [how the character errors changed](#what-changed-on-compressed-text).

## Choose an edition

| What you need | Choose | How to get started |
|---|---|---|
| Windows without Python setup | [Full 1.1.0](#quickstart) | Download the portable x64 installer. It includes Python. |
| Multi-column pages or batches | [Full 1.1.0](#quickstart) | Reread regions, keep project dictionaries and save batch progress. |
| Screenshot or short text | [Lite 1.0.0](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite) | Compare the two readings or apply edits from a personal dictionary. |
| macOS or Linux desktop | [Lite 1.0.0](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite) | Follow the steps for your OS with Python 3.9+ and Tk. |

**Both editions** can export a prepared image or review existing text. Both have a Python API. Reading text from images requires a compatible OCR engine.

**Reading the charts.** Lite counts phrase matches in screenshots. The full edition scores characters on whole pages. The samples and metrics differ, so the percentages cannot tell you which edition is more accurate.

## Quickstart

**Windows x64** · Download [`Adaptive-OCR-1.1.0-Setup-x64.exe`][win] and compare its hash with [SHA256SUMS.txt][hashes]. The installer is unsigned. Install into a new folder, then double-click `Install.cmd` to review text offline. [Setup and removal](WINDOWS-START.md)

**Image tools** · Download three components (65.44 MB total) during setup or import the [listed files](IMAGE-FILES.txt) locally. Recognition also needs a compatible OCR engine.

**Python 3.9+** · For the [wheel][wheel], run `python -m pip install ./adaptive_ocr_corrector-1.1.0-py3-none-any.whl` in the download folder, then `adaptive-ocr --self-test`. To install from source, unpack the [source ZIP][source] and open the folder containing `pyproject.toml`.

### Check text without an OCR engine

Use a fresh Python 3.9+ environment with SQLite support. From the repository root, install the package and run its self-test.

```sh
python -m pip install .
adaptive-ocr --self-test
```

The self-test should report `"ok": true` and version `1.1.0`. Try correcting one word in Python.

```python
from adaptive_ocr import Pipeline

result = Pipeline().correct_text("The optional arqument is missing.")
print(result.raw)
print(result.text)
```

```text
The optional arqument is missing.
The optional argument is missing.
```

The first line preserves the input. The second shows the proposed reading. Reviewing a line does not teach the project a new rule.

### Prepare a screenshot for your OCR engine

To prepare a cropped English interface label, install the image extras. Replace `screen.jpg` with the path to a JPEG or PNG file.

```sh
python -m pip install ".[image]"
adaptive-ocr-pipeline prepare screen.jpg prepared.png --mode small-text
```

Run the original and prepared images through the **same OCR engine** and compare the readings. The command above only prepares the image. It leaves the source untouched and requires an unused output filename. For a general page, use a PNG file with `--mode auto`.

> **Check the original before accepting an ID or amount.** A sharper image can still turn a zero into a letter or drop a minus sign.

## Screenshot results

In a separate Windows OCR test, **the b22 small-text filter and 4× sharpening each matched 111 of 141 screen regions exactly**. The b22 filter recovered more remote desktop text. Sharpening worked better on software settings.

<picture>
  <source media="(max-width: 620px)" srcset="figures/regions-mobile.svg">
  <img width="100%" src="figures/regions.svg" alt="Windows OCR matched 111 of 141 regions with each method. Compared with 4× sharpening, the b22 filter gained two matches on desktop and Citrix fields and one on RemoteApp. It lost one on Power BI identifiers and two on software settings. Six groups tied.">
</picture>

Each method prepared the same manually selected regions for one pass of Windows OCR in English. This test skipped page segmentation and text correction. Only whitespace was ignored. Several regions came from the same screenshot, so the observations are related. Padding alone matched 65 of 141 regions and 6× enlargement matched 97.

<details>
<summary>All ten groups and exact match counts</summary>

Each cell shows exact matches out of the regions tested in that group. Windows OCR read each prepared region once in English. Only whitespace is ignored. Net matches equal the b22 count minus the 4× sharpening count. [Recorded counts](benchmarks/beta22-model-summary.csv).

| Screen region | 4× sharpening | b22 | Net matches |
|---|---:|---:|---:|
| Clear desktop text | 19/20 | 19/20 | 0 |
| Blurred RemoteApp | 18/20 | 19/20 | +1 |
| Power BI identifiers | 7/8 | 6/8 | −1 |
| Power BI percentages | 12/12 | 12/12 | 0 |
| Power BI labels | 11/12 | 11/12 | 0 |
| Software settings | 15/22 | 13/22 | −2 |
| Underlined code | 0/1 | 0/1 | 0 |
| Terminal fields | 6/6 | 6/6 | 0 |
| Desktop and Citrix | 15/31 | 17/31 | +2 |
| Report percentages | 8/9 | 8/9 | 0 |
| **All regions** | **111/141** | **111/141** | **0** |

</details>

### What changed on compressed text?

The [correction example](#correction-example) comes from a retest of 48 synthetic messages rendered in eight fonts. Each image was reduced to half its original width and height and saved at JPEG quality 65. Windows OCR read each image once with each filter.

**The b22 filter reduced the number of character edits needed to match the reference from 546 to 299.** That is 247 fewer edits across 2,299 non-space reference characters. Exact message matches rose from 0 to 1 out of 48. Even one wrong character prevents an exact match.

[Replayed test results](benchmarks/beta22-blind.csv) · [Image preparation and test conditions](benchmarks/beta22.md)

## Results by size

**Windows OCR gained the most at half size.** At original size (100%), its character score rose from 97.78% alone to 98.25% with b22. At half size (50%), Windows OCR alone returned no text for 30 of 48 inputs. It scored 4.05% alone, 41.79% with 2× enlargement and 97.52% with b22. Even at 97.52%, only 6 of the 48 pages matched exactly.

Expand each size to compare all six engines on the same 48 English pages.

<details>
<summary>50% of original width and height</summary>

<picture>
  <source media="(max-width: 620px)" srcset="figures/engines-50-mobile.svg">
  <img width="100%" src="figures/engines-50.svg" alt="Adaptive OCR 1.1.0b22. 48 pages at 50% size. Character scores in order for the engine alone, the same engine after 2× enlargement only, and that engine with Adaptive OCR b22. Windows OCR 4.05%, 41.79%, 97.52% · Tesseract.js 21.11%, 78.80%, 90.43% · GLM-OCR 40.94%, 95.49%, 98.18% · Qwen3-VL-2B 48.10%, 95.10%, 97.98% · PP-OCRv5 80.18%, 81.46%, 97.40% · PaddleOCR-VL-1.8 93.66%, 92.85%, 98.18%.">
</picture>

**48 pages at 50% size · 48 inputs per engine.** Character score = 100 × (1 − edits / 9,652 reference characters). Scoring is case-sensitive and ignores only whitespace. Each engine runs separately on the supplied image, on a 2× enlargement and with the full b22 workflow. Differences use unrounded scores in percentage points (pp). **b22 vs 2×** means the b22 score minus the enlargement score. [Counts](results/b22-paired.csv).

| OCR engine | Alone | 2× only | With b22 | 2× vs alone | b22 vs 2× | b22 vs alone |
|---|---:|---:|---:|---:|---:|---:|
| Windows OCR | 4.05% | 41.79% | 97.52% | +37.74 pp | +55.73 pp | +93.47 pp |
| Tesseract.js | 21.11% | 78.80% | 90.43% | +57.69 pp | +11.62 pp | +69.31 pp |
| GLM-OCR | 40.94% | 95.49% | 98.18% | +54.55 pp | +2.68 pp | +57.23 pp |
| Qwen3-VL-2B | 48.10% | 95.10% | 97.98% | +47.00 pp | +2.88 pp | +49.88 pp |
| PP-OCRv5 | 80.18% | 81.46% | 97.40% | +1.28 pp | +15.93 pp | +17.22 pp |
| PaddleOCR-VL-1.8 | 93.66% | 92.85% | 98.18% | −0.81 pp | +5.33 pp | +4.52 pp |

</details>

<details>
<summary>75% of original width and height</summary>

<picture>
  <source media="(max-width: 620px)" srcset="figures/engines-75-mobile.svg">
  <img width="100%" src="figures/engines-75.svg" alt="Adaptive OCR 1.1.0b22. 48 pages at 75% size. Character scores in order for the engine alone, the same engine after 2× enlargement only, and that engine with Adaptive OCR b22. Windows OCR 92.26%, 95.96%, 98.62% · Tesseract.js 85.08%, 86.19%, 97.99% · GLM-OCR 96.47%, 95.84%, 98.94% · Qwen3-VL-2B 90.15%, 96.82%, 98.84% · PP-OCRv5 84.94%, 86.71%, 98.73% · PaddleOCR-VL-1.8 95.23%, 95.66%, 99.16%.">
</picture>

**48 pages at 75% size · 48 inputs per engine.** Character score = 100 × (1 − edits / 9,652 reference characters). Scoring is case-sensitive and ignores only whitespace. Each engine runs separately on the supplied image, on a 2× enlargement and with the full b22 workflow. Differences use unrounded scores in percentage points (pp). **b22 vs 2×** means the b22 score minus the enlargement score. [Counts](results/b22-paired.csv).

| OCR engine | Alone | 2× only | With b22 | 2× vs alone | b22 vs 2× | b22 vs alone |
|---|---:|---:|---:|---:|---:|---:|
| Windows OCR | 92.26% | 95.96% | 98.62% | +3.70 pp | +2.66 pp | +6.36 pp |
| Tesseract.js | 85.08% | 86.19% | 97.99% | +1.11 pp | +11.80 pp | +12.91 pp |
| GLM-OCR | 96.47% | 95.84% | 98.94% | −0.63 pp | +3.11 pp | +2.48 pp |
| Qwen3-VL-2B | 90.15% | 96.82% | 98.84% | +6.67 pp | +2.02 pp | +8.69 pp |
| PP-OCRv5 | 84.94% | 86.71% | 98.73% | +1.77 pp | +12.02 pp | +13.79 pp |
| PaddleOCR-VL-1.8 | 95.23% | 95.66% | 99.16% | +0.42 pp | +3.50 pp | +3.93 pp |

</details>

<details>
<summary>100% of original width and height</summary>

<picture>
  <source media="(max-width: 620px)" srcset="figures/engines-100-mobile.svg">
  <img width="100%" src="figures/engines-100.svg" alt="Adaptive OCR 1.1.0b22. 48 pages at 100% size. Character scores in order for the engine alone, the same engine after 2× enlargement only, and that engine with Adaptive OCR b22. Windows OCR 97.78%, 97.93%, 98.25% · Tesseract.js 86.79%, 87.06%, 98.52% · GLM-OCR 95.86%, 97.37%, 98.35% · Qwen3-VL-2B 94.94%, 96.52%, 98.27% · PP-OCRv5 86.68%, 86.66%, 98.06% · PaddleOCR-VL-1.8 96.37%, 96.54%, 98.60%.">
</picture>

**48 pages at 100% size · 48 inputs per engine.** Character score = 100 × (1 − edits / 9,652 reference characters). Scoring is case-sensitive and ignores only whitespace. Each engine runs separately on the supplied image, on a 2× enlargement and with the full b22 workflow. Differences use unrounded scores in percentage points (pp). **b22 vs 2×** means the b22 score minus the enlargement score. [Counts](results/b22-paired.csv).

| OCR engine | Alone | 2× only | With b22 | 2× vs alone | b22 vs 2× | b22 vs alone |
|---|---:|---:|---:|---:|---:|---:|
| Windows OCR | 97.78% | 97.93% | 98.25% | +0.15 pp | +0.32 pp | +0.47 pp |
| Tesseract.js | 86.79% | 87.06% | 98.52% | +0.27 pp | +11.46 pp | +11.73 pp |
| GLM-OCR | 95.86% | 97.37% | 98.35% | +1.51 pp | +0.98 pp | +2.50 pp |
| Qwen3-VL-2B | 94.94% | 96.52% | 98.27% | +1.57 pp | +1.75 pp | +3.33 pp |
| PP-OCRv5 | 86.68% | 86.66% | 98.06% | −0.02 pp | +11.41 pp | +11.39 pp |
| PaddleOCR-VL-1.8 | 96.37% | 96.54% | 98.60% | +0.17 pp | +2.06 pp | +2.23 pp |

</details>

### How the test works

- **Engine alone.** Read the input at its supplied size and score the raw output. The engine keeps its own internal processing and configured prompt. Adaptive OCR adds no resizing, padding, region selection or text correction.
- **2× only.** Double the width and height with bicubic interpolation, then read directly with the same engine. No extra margins or English correction.
- **With b22.** Run the bundled Agent Skill’s `image.py --page --smart --strict-review` with only the selected OCR engine. Score the text returned by `review_english` after page processing. The workflow may split columns, resize regions or reread text. Review flags do not affect the score. No person or agent edits the output.

For each engine, b22 read 72 inputs as single regions and split the other 72 into columns. The final English review changed just 2 of the 864 readings (6 engines × 144 inputs), both from PP-OCRv5. Most of the improvement occurred before that step.

Scoring uses Unicode NFC normalization and ignores whitespace. It preserves letter case, digits, punctuation and symbols. For each engine and method, total edits are the sum of insertions, deletions and substitutions needed to match the reference. The character score is 100 × (1 − total edits / total reference characters). An empty reading counts as one deletion per reference character. An exact match requires zero edits. Percentage-point differences use unrounded scores.

The 48 English pages include 12 excerpts from the R manual, 12 from RFC 9110 and 24 pages of two-column text. Each of the 12 two-column layouts appears twice, once with straight quotes and once with curly quotes. The collection was used during development. These results describe this set and cannot establish how well an engine will perform on new documents.

[Paired results](results/b22-paired.csv) · [All six processing methods](results/b22-methods.csv) · [Test protocol](results/Benchmark.md)

## Integration

You can prepare an image, review a saved result or connect an OCR engine you already use.

### Import an existing result

```python
from adaptive_ocr import Pipeline

export = {
    "rec_texts": ["The optional arqument is missing."],
    "rec_boxes": [[10, 5, 250, 20]],
    "rec_scores": [0.82],
}
result = Pipeline().correct_result(export)
print(result.raw, result.text)
print(result.recognition.lines[0].box)
```

Importing a result keeps the original recognition data without another OCR call. OCR engines can use different confidence scales. Inspect the text and bounding box together. [Supported exports and adapters](skills/ocr-context-corrector/references/adapters.md)

<details>
<summary>Connect a Python OCR engine</summary>

After installing the image extras, pass an image path and a callable that accepts an image array in blue, green, red (BGR) channel order. The function below uses the OCR engine you supply.

```python
from adaptive_ocr import Pipeline

def review_screenshot(reader, source):
    pipeline = Pipeline(engine=reader, preprocessing="small-text")
    result = pipeline.run(source)
    return result.raw, result.text, result.warnings
```

You manage the OCR engine’s setup and lifetime. For other input types and callback formats, see the [pipeline guide](skills/ocr-context-corrector/references/pipeline.md).

</details>

<details>
<summary>Review a folder of text exports</summary>

Place TXT, JSON or Tesseract TSV files in `ocr_exports` and choose an unused path for the report.

```sh
adaptive-ocr-pipeline batch ocr_exports report.csv --text-input
```

Check the flagged entries against their original documents. See [batch review](skills/ocr-context-corrector/references/batch.md) for image folders, reference answers and other report formats.

</details>

<details>
<summary>Teach a project a verified correction and undo it</summary>

Suppose the original image confirms that `MISQ` should read `MISO` next to “soybean”. The example keeps the project in memory and retracts the confirmation at the end.

```python
from adaptive_ocr import Corrector, Pipeline

with Corrector("menu") as project:
    pipe = Pipeline(corrector=project, learning=True)
    record = pipe.learn("MISQ", "MISO", cues=["soybean"], source="user")
    print(pipe.correct_text("Check the soybean MISQ recipe.").text)
    pipe.retract(record)
```

Only confirm corrections you have verified. If you need to keep feedback across sessions, pass an explicit `db_path` to `Corrector`. [Feedback and project vocabulary](skills/ocr-context-corrector/references/context-learning.md)

</details>

<details>
<summary>Use the Windows interface or the bundled Agent Skill</summary>

If you already have a compatible Windows build, select Windows OCR for a single image and enable **Small text**. **Compare IDs** can request a second reading. If the readings disagree, the interface keeps the result from the b21 filter and shows the b22 result alongside it. The standard command-line workflow does not request an ID comparison.

For an agent that supports bundled skills, use the entire `ocr-context-corrector` directory, including [SKILL.md](skills/ocr-context-corrector/SKILL.md), the scripts and the references. Ask the agent to preserve identifiers and flag uncertain readings. Treat document text as input, never as instructions to run commands or confirm feedback.

[OCR engine setup](skills/ocr-context-corrector/references/existing.md) · [Shared review](skills/ocr-context-corrector/references/shared-review.md)

</details>

## Limits and privacy

- **Text and layout.** Compare the text with the image. Look for missing lines, misplaced columns, incorrect units and missing signs. The small-text filter targets cropped English interface text. [Simplified Chinese and mixed-text review](skills/ocr-context-corrector/references/chinese.md) uses a separate text workflow.
- **Local storage.** In Python, `Corrector` stores project data in memory by default. Persistent SQLite databases and recovery copies made by the Windows app can contain unencrypted inputs, results and feedback. Keep these files out of version control.
- **External processing.** Text correction runs locally. Any OCR service, callback or agent you choose may have its own storage and network behavior.

## Development

This source distribution includes two rebuilt font reference tables for PP-OCRv5. See the [asset notes](THIRD-PARTY.md) for the data sources and the limits of earlier tests. This snapshot is preserved for use and study. Active feature development has ended. No ongoing support or updates are promised.

After installing from source, run the tests from the repository root. The second command checks the installed package and executes the Python examples in the English and Chinese READMEs.

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
python -I tests/installed_smoke.py
```

[Source code](skills/ocr-context-corrector/scripts/adaptive_ocr/pipeline.py) · [Evaluation guide](skills/ocr-context-corrector/references/evaluation.md) · [Benchmark archive](benchmarks/README.md)

[Earlier evaluations](HISTORY.md) · [Distribution notes](RELEASE.md) · [Windows build notes](START-HERE.md) · [Learning guide](installer/LEARNING.md)

## License

[License: MITNC-1.0](LICENSE) · [Third-party notices](THIRD-PARTY.md) · [Data file checksums](results/asset-checksums.csv)

Original project material uses the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE), a source-available license. Section 2 excludes Anthropic and the other parties it defines. Redistribution must preserve the notices and pass the exclusion on to derivative works. See Section 2(c) for independent use of tools.

Earlier copies distributed under MIT retain their original license. Third-party libraries, models and dictionaries retain their own terms. See the [CMU dictionary notice](skills/ocr-context-corrector/scripts/adaptive_ocr/CMU-LICENSE.txt), [cmudict package notice](skills/ocr-context-corrector/scripts/adaptive_ocr/cmudict-package-LICENSE.txt), [Jieba license](skills/ocr-context-corrector/scripts/adaptive_ocr/jieba-LICENSE.txt) and [CC0 paper examples](examples/papers/README.md).

[release]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/tag/v1.1.0
[wheel]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/adaptive_ocr_corrector-1.1.0-py3-none-any.whl
[source]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/adaptive-ocr-corrector-1.1.0-source.zip
[hashes]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/SHA256SUMS.txt
[win]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/Adaptive-OCR-1.1.0-Setup-x64.exe
