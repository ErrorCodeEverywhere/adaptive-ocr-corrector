# Third-party materials and generated data

Adaptive OCR Corrector 1.1.0 is distributed as source. MITNC-1.0 applies to original project material. The permissions and notices for third-party material remain separate. Earlier copies supplied under MIT retain their original terms. This document accompanies the source and the Python package. Package files below are relative to the installed `adaptive_ocr` directory, located at `skills/ocr-context-corrector/scripts/adaptive_ocr/` in the source.

## Dictionary data

- **English.** `english.txt` contains 117,467 unique lowercase headwords. For each line of `cmudict/data/cmudict.dict` from [cmudict 1.1.1](https://pypi.org/project/cmudict/1.1.1/), retain the first token only if it matches `[a-z]{2,40}`, then deduplicate and sort. The extraction used the dictionary file directly. No Python implementation of the wrapper is included. The [CMU data notice](https://github.com/cmusphinx/cmudict/blob/master/LICENSE) is retained as `CMU-LICENSE.txt`. The wrapper's separate GPLv3 notice is retained as `cmudict-package-LICENSE.txt`. The upstream wheel SHA-256 was `4b4737c0fa52375b1601d7b63824f155879a824064b6ecac07d347eae60fc046`.
- **Chinese frequency data.** `han-terms.txt` contains 97,963 entries derived from [Jieba](https://github.com/fxsjy/jieba). The input is identified by its exact SHA-256 rather than an inferred release number. The digest of `dict.txt` was `7197c3211ddd98962b036cdf40324d1ea2bfaa12bd028e68faa70111a88e12a8`. Keep one to six Han characters in U+4E00 through U+9FFF. For multi-character entries exclude frequencies below eight and tags beginning with `nr`. Sort by term. The [MIT notice](https://github.com/fxsjy/jieba/blob/master/LICENSE) is included as `jieba-LICENSE.txt`.
- **Chinese similarity data.** `han-shapes.txt` contains 20,992 text rows of neighboring characters. It contains no font files or glyph images. The table compares centered, pooled 24-pixel renderings at weight 400 from [Noto Sans SC](https://github.com/notofonts/noto-cjk/blob/main/Sans/LICENSE) version 2.04 and [Noto Serif SC](https://github.com/notofonts/noto-cjk/blob/main/Serif/LICENSE) version 2.02, both under SIL OFL 1.1. The input SHA-256 digests in the same order are `763146584cf0710223441356b4395e279021b0806c196614377a7a0174ae074a` and `a4aed9985a5916fbf6690456f8732a9fccd517938e353165d4142b4f11a39280`.

All three text resources and their existing dictionary notices were reproduced from the local source inputs and compared byte for byte before packaging.

## PP-OCRv5 reference tables

The two reference tables in this source snapshot were rebuilt using [DejaVu](https://github.com/dejavu-fonts/dejavu-fonts/blob/master/LICENSE) inputs. `DejaVu-LICENSE.txt` preserves the Bitstream Vera and Arev notices. No font binary or character sheet is distributed. The earlier tables rendered with proprietary system fonts are excluded.

- `panel_profiles.npz` stores 484,848 pooled profiles of synthetic fragments using regular and bold DejaVu Sans, Serif and Sans Mono. It supports checks of ambiguous short fields.
- `font_checks.npz` holds character widths and ink moments from 216 style settings. The 18 combinations consist of 12 pinned faces plus six horizontally condensed renderings, each at six sizes and two polarities. No OCR answers or benchmark image regions enter the builders.

The PP-OCRv5 page workflow was rerun after substitution. Across 144 English inputs, all normalized readings and review flags matched the original b22 run. The final output had 561 edits across 28,956 reference characters, with 68 exact matches. The result is specific to the six-engine comparison set. Historical short-field tests with earlier font tables have not been rerun in full. Always check critical IDs against the image.

### Rebuilding the tables

From the source root, use Node with Playwright and Chrome, and Python with the image extras. Use a local copy of the DejaVu TTF files listed in `benchmarks/reference-fonts.json`, available in Matplotlib's `mpl-data/fonts/ttf` directory. The builder checks SHA-256 before loading each font. Replace `FONT_DIRECTORY` with the path to that directory. Use new output paths outside the source tree. Rendering may vary with the browser and platform.

```sh
node benchmarks/paddle_b17_profiles.cjs ../profile-input FONT_DIRECTORY
python -I -B benchmarks/build_panel_profiles.py ../profile-input ../panel_profiles.npz
node benchmarks/paddle_b18_glyphs.cjs ../glyph-input FONT_DIRECTORY
python -I -B benchmarks/build_font_checks.py ../glyph-input ../font_checks.npz
```

## Local image filters

The ten original image filters are numeric convolution parameters. Their training scripts used synthetic raster pairs, including rendered random strings, grayscale patches, colored strokes, scale changes and JPEG degradation. The renderers used local fonts such as Arial, Calibri, Consolas, Segoe UI, Tahoma and Verdana. The filters estimate pixel intensities. The package contains no font files, original training images, user records or customer documents.

Each distributed filter matched its archived training output by SHA-256. The main lineage is as follows.

- `stroke_filter.npz` was trained on synthetic screen text. `desktop_strokes.npz` continued this model on desktop renderings. Further training led to `mono_strokes.npz` and then `faint_strokes.npz`.
- `review_strokes.npz` uses generated text patches. `panel_strokes.npz` uses synthetic color pairs. See `benchmarks/train_panel_strokes.py`.
- `jpeg_strokes.npz` continues the faint-stroke branch. The deeper `jpeg_detail.npz` continues the JPEG branch. `ui_strokes.npz` and `bitmap_strokes.npz` derive from the desktop and monochrome branches respectively. The later generators include a bank of 1,800 random strings produced with seed 414670.

## Examples and optional dependencies

The six paper crops are two resolutions of passages from three CC0 articles. The paper authors, identifiers and crop coordinates appear in `examples/papers/README.md`. The historical benchmark tables report measurements. Raw evaluation documents and Python tutorial screenshots are excluded. The installer guide shows earlier interface versions with demonstration data.

Python, optional image libraries, OCR engines, model files and service runtimes have their own terms. The Windows source includes download references and checksums in `installer/downloads.json`. The Python package does not embed those downloads. Review the respective supplier terms before acquiring or redistributing them. This source distribution includes no prebuilt Windows executable or offline dependency cache.

