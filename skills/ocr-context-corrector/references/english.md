# English and Python review

## Choose an entry point

From the repository root after installation, try the two examples below. The standalone Skill uses `python scripts/english.py` with the same arguments from the Skill directory.

```sh
adaptive-ocr-english examples/english-review.txt
adaptive-ocr-english examples/python-ocr.txt --python
```

`review_english(text)` reviews prose. `review_python(text)` parses a snippet locally. Each returns `raw`, a proposed `text` and a list of `findings`. All offsets are half-open character positions within that result's `raw`. A zero-width range means insertion. These functions never save a correction.

`review_page` and `review_paddle_page` include this pass for text or code blocks without Han characters or protected boxes. `analysis.raw` refers to the layout preview after reordering and local rereads. `page.raw` retains the initial nonblank readings. Paddle adapters omit blank decoder results, so row indices count nonblank entries. To disable the pass, use `english=False` or `adaptive-ocr-layout FILE --kind auto --no-english`. The original single-block and document commands remain separate.

## Evidence and safeguards

- English proposals use short visual substitutions with sentence cues or another spelling in the paragraph. Offsets and supporting words are recorded. Protected spans, URLs and identifier-like tokens limit the evidence window. Mark names and sensitive fields explicitly. Lexicons cannot distinguish every proper name from a typo.
- `suggestion` enters the preview. `review` keeps the source. For example, a Boolean context can raise a question about `fake` without replacing a legitimate word. A possible built-in exception name also needs confirmation. This is a limited set of word confusions, not general text generation.
- To supply a project cue, pass `terms={"model": ["sensor"]}` or use `--terms` with a trusted JSON mapping of English words to cue lists. The mapping is temporary. Only a verified answer should enter a project database.
- The standalone prose command can use the optional verified [local English model](document.md) through `--model DIR --max-masks 8`. It ranks visually close candidates with the target masked. A model is not needed for the default path.
- In automatic page mode, successful English rereads can justify more crop attempts. The default budget can rise from three to six after two readings with confidence at least 0.93 and at least four English-like tokens each. This applies to visible gaps only. An explicit budget always wins. An optional weak reread that would discard a recognized English word can be withheld. This does not guarantee correct recovery of gaps or private fields.

## Static Python checks

The parser never runs imports or evaluates the code. It keeps a parseable snippet unchanged, even if a minus sign might have been an equals sign. For broken input it checks a small set of punctuation and indentation edits. It suggests a change only when exactly one candidate parses as a complete snippet. Ambiguous or incomplete input stays flagged. Strings, comments, unresolved quotes and protected locations restrict repairs. The local Python version determines supported grammar.

Status `parsed` means the syntax tree could be built. `suggestion` means an edit needs visual verification. `review` means unresolved. `skipped` covers parser and input limits, including more than 32,768 characters or excessive complexity. The check does not establish runtime safety or semantic correctness. Never execute OCR-derived code as a test.

## Evaluation

We captured 96 distinct regions of Python 3.13 documentation at normal and half scale. The first two batches informed development. The last 32 regions came from different [tutorial](https://docs.python.org/3.13/tutorial/inputoutput.html) and [HOWTO](https://docs.python.org/3.13/howto/enum.html) pages. Each version used the same local PP-OCRv5 mobile boxes and recognized strings. We removed empty spans for both baselines. The 0.17.0a1 run otherwise rejected some inputs. Scoring compared frozen predictions with visible browser text. No feedback database or test reference entered the correction functions.

| Final batch | Raw | 0.17.0a1 | 0.18.0a1 |
| --- | ---: | ---: | ---: |
| Prose, half scale, 6,852 characters | 1,897 | 132 | 36 |
| Prose, normal scale, same content | 8 | 8 | 8 |
| Code, half scale, 2,308 characters | 516 | 61 | 61 |
| Code, normal scale, same content | 1 | 1 | 1 |

Each cell counts per-image character edits summed after NFKC normalization and case folding, keeping ASCII letters and digits. This excludes spacing, punctuation and case. Keeping case and punctuation but removing whitespace yielded 1,996, 176 and 75 edits for half-scale prose. Three of 20 images improved over the previous version. The other 17 tied. The optional masked model reduced the default total by one further edit. These results do not establish similar gains on other layouts.

Nine of 12 normal-scale code previews parsed before the change and ten after. At half scale two parsed in both versions. Parsing is a diagnostic, not a measure of exact recovery. Separate clean-text controls used the 96 original passages and snippets. None changed in that control. A deterministic one-glyph stress test on 60 prose passages recovered six original passages without a model and eleven with the local model. Those synthetic examples are not included in the screenshot scores. The original catalog-only release cannot process these open pages directly.
