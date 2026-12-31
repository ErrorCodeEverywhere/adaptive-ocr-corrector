# Adaptive OCR Corrector 1.1.0b22 | Six-engine test

**31 December 2026 · Local Windows run · English OCR.** The question is how the output of a fixed OCR engine changes when Adaptive OCR processes the same input. This comparison measures an entire reading workflow. It does not establish the accuracy of a model under other prompts, hardware, language settings or software versions.

[Paired comparisons](b22-paired.csv) · [All six methods](b22-methods.csv)

## Inputs

The original six-engine collection contains 48 English page images. Twelve are R manual excerpts, twelve are RFC 9110 excerpts, and twelve two-column layouts appear twice with straight and curly quotes. Every page appears at 100%, 75% and 50% of original width and height. These are **144 inputs per engine from 36 content groups**. Repeated sizes and quote variants are related. The three sizes receive equal weight in the pooled character score because they have the same references.

Each size contains 9,652 reference characters after normalization. Across three sizes there are 28,956 per engine. Inputs and answers were frozen before this rerun. The images were used in earlier development, so these measurements describe regression performance on a familiar collection. They cannot predict general accuracy. The separate JPEG and cropped-screen studies in the README use different inputs and outcomes.

## Paired reading paths

Each of the six engines processed every input. One reader was configured per path. The Python benchmark rotated the order of direct reading, 2× enlargement and smart page reading across inputs. A separate command-line process ran the Skill path after warm-up on an unrelated line. The benchmark never supplied the reference text to the readers. The same image order and preprocessing rules were used for every engine.

| Method in the data files | What was scored |
|---|---|
| Engine alone | `OCR.read(image, mode="direct").raw` on the supplied pixels. No Adaptive OCR enlargement, padding, segmentation or text changes. Built-in engine operations and its configured prompt remain in use. |
| Engine with 2x enlargement only | Bicubic interpolation doubles width and height, then the same direct call reads the enlarged image. No added margins. |
| Engine then English text review only | `review_english` on the same raw string. No second image read. |
| Adaptive OCR b22 Python smart page | One configured reader through `OCRRouter.read_page(smart=True)`. |
| Adaptive OCR b22 Skill smart page | The b22 Skill's `scripts/image.py` with the same reader and `--page --smart --strict-review`. |
| Engine with Adaptive OCR b22 and English review | The preceding Skill output after `review_english`. This is the enhanced bar in the README. |

This gives 864 input–engine pairs, 3,456 image-processing runs and 5,184 scored outputs. Two text-only stages reuse new readings from this run. A smart page may use several crops or retries, so the number of underlying OCR calls can exceed the number of runs. The English pass is automatic. Review flags do not remove difficult pages or earn credit. No human revisions, learned user vocabulary or agent-generated answers enter the scores.

## Scoring and interpretation

1. Apply Unicode NFC normalization. Remove whitespace and preserve case, punctuation, numerals and reading order.
2. Count the minimum number of single-character insertions, deletions and substitutions for each input. An empty output incurs one deletion per reference character.
3. Add edits across the selected inputs. Character score (%) = 100 × (1 − total edits / total reference characters). Higher is better. An exact reading has zero edits.
4. The chart shows two differences in percentage points. Subtract the direct score from the 2× score, then subtract the 2× score from the b22 score. Their sum before rounding equals the total b22 gain over direct reading. The b22 run starts from the original input. It does not take the enlarged image as its starting point. A gain of ten points is a change from 80% to 90%, for example. In both scores the denominator is the number of reference characters in the same inputs.
5. An input improves when its edit count falls. A regression means more edits. Ties count equal edit distances even if the two strings differ. These counts weight each image equally, while the character score weights longer reference strings more heavily.

The primary comparison uses all three sizes. A distribution check repeated the PP-OCRv5 Skill path after rebuilding its font tables. All 144 normalized outputs and review flags matched the measured build. See [asset notes](../THIRD-PARTY.md). Compare with the 2× control to see how far a simple resize gets. The remaining gap measures a combination of image preparation, page handling, possible extra reads and text review. It does not isolate a specific component. Timings are excluded from the README because some local jobs ran concurrently.

## What the paired checks showed

All six engines improved on the pooled character score compared with both direct reading and simple enlargement. The gain over direct reading ranged from 3.56 to 33.43 percentage points. Results for individual pages varied. For example, the PP-OCRv5 workflow reduced edits on 90 inputs, tied on 38 and increased edits on 16. Six previously exact readings across the six engines became imperfect, two each for PP-OCRv5, Windows OCR and PaddleOCR-VL-1.8.

With Windows OCR, 30 half-size inputs yielded no text on the direct path. All received a nonempty result after 2× enlargement and after b22. This helps explain why the pooled gain is much larger than the gain at original size. The high character score should not be read as the share of perfect images.

Each smart path reported 72 single regions and 72 split-column decisions per engine. The Python and CLI smart page outputs agreed on all 864 normalized readings. The final English review changed two PP-OCRv5 outputs and reduced the total error count for that engine from 563 to 561. No other engine’s normalized output changed at that last stage.

The 864 direct readings and 864 enlargement-only readings matched their archived 1.0.0 counterparts after normalization. The enhanced bars use b22 outputs from this rerun. The two comparisons use the same engine and image for all three reading paths.

## Runtime and checks

The b22 Python wheel and the Skill shared 99 byte-identical library files. Python 3.13.17 ran the existing local adapters with NumPy 2.2.6, Pillow 13.0.0 and OpenCV 4.10.0. The local reader environment supplied the following components.

- Windows Media OCR with English recognition.
- Tesseract.js 6.0.1 with English 4.0.0 trained data.
- PP-OCRv5 mobile detection with the English mobile reader, PaddleOCR 3.8.0 and PaddlePaddle 3.2.2 on four CPU threads.
- GLM-OCR Q8_0, Qwen3-VL-2B-Instruct Q8_0 and PaddleOCR-VL-1.8 GGUF with their paired projectors. The local vision adapter used its configured engine prompt, a 384-token ceiling, seed 42 and temperature zero. Asset versions follow the b22 download manifest.

Input hashes and the answer manifest were checked before scoring. A separate dynamic-programming implementation verified the edit distances computed by the bit-vector scorer. Counts, labels, score denominators and paired differences were checked against the per-image records. The exported CSV files contain aggregate counts and scores only. Source images, reference passages and individual OCR outputs stay local.

For provenance, the input order manifest has SHA-256 `becd2a10e406e6c96d4606a524ec3b0346b96c93f126c06d2f046fdea1d1c39e`. The reference manifest has SHA-256 `0fe077ba01dd513b9b87df5dcae7346522bfcf7280c3595acba0437f76590f46`. The original benchmark wheel, before the two font tables were replaced, has SHA-256 `ec2c13cb5603841f936e65759c75f9cb94a7c5e2cbaf0ec7ec968d6b7c891abd`.

