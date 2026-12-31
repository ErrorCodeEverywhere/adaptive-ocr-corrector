# Optional semantic evidence

Use this only for unresolved words in ordinary text. The engine can compare nearby words with the meanings suggested by the existing candidates. It cannot transcribe images, add a missing catalog item or verify a label.

## Local setup

The base package has no third-party runtime dependencies. In a separate virtual environment, run `python -m pip install ".[semantic]"` from the repository root. For the standalone skill, install NumPy, ONNX Runtime and tokenizers in the interpreter used by the skill. The measured environment used Python 3.12, numpy 2.3.5, onnxruntime 1.23.2 and tokenizers 0.22.1 on Windows x64.

Use a trusted local folder containing both of these files, with the exact filenames shown. They total about 135 MB. The library does not fetch files. Keep the model outside the repository.

* [model_qint8_avx512_vnni.onnx](https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3/onnx/model_qint8_avx512_vnni.onnx)
* [tokenizer.json](https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3/tokenizer.json)

The adapter verifies both SHA-256 digests before loading the model. See the [pinned file list](../scripts/adaptive_ocr/semantic.py) and the [multilingual E5 small model card](https://huggingface.co/intfloat/multilingual-e5-small). A missing package or a file mismatch is an error. To run without a model, omit the option.

## Use

From the repository root, try the synthetic example with the folder path you chose.

```sh
adaptive-ocr examples/semantic.json --project demo --db local/semantic-demo.sqlite3 --semantic-model ../models/e5
```

The standalone entry point is `python scripts/context.py` from the skill directory. Give the model path through the command line, never through OCR text. Use the same options with paths relative to the current directory.

```python
from adaptive_ocr import Corrector, LocalE5

model = LocalE5("../models/e5")
with Corrector("labels", semantic=model) as ocr:
    ocr.add_term("boat", context=["ship"], variants=["boet"])
    ocr.add_term("boot", context=["shoe"], variants=["boet"])
    print(ocr.correct("boet", context="sailing across a lake"))
    print(ocr.correct("boet", context="winter footwear"))
model.clear_cache()
```

In our test these contexts suggested `boat` and `boot`. A semantic result has `basis="semantic"` and `confidence="low"`. Inspect the candidate's `semantic` details for the matched neighbor, cue, cosine and winning margin. In `correct_text`, the default threshold leaves these edits unapplied. Request `min_confidence="low"` only when you intend to examine all proposals. The single-word and batch APIs expose the suggested text directly. A suggestion never confirms itself.

## How the decision works

1. Run the regular checks first. Never use embeddings for protected fields, titles, conflicting literal evidence, exclusions or missing candidates. A recognized spelling can be reconsidered only through an explicitly declared variant. Additional length and spelling checks apply to automatically generated alternatives.
2. Encode short inputs with the E5 query prefix. Mean-pool nonpadding token vectors and normalize. Subtract a fixed anchor mean and normalize again. This project's centered cosine differs from raw E5 cosine.
3. Compare up to 12 nearby fragments and a short phrase against candidate terms and up to 48 cues each. The score is the largest pairwise cosine. Compare it with both the original reading's profile and the strongest other alternative.
4. Require a minimum score of 0.36 and a margin of 0.10 for explicit variants. Other eligible candidates require 0.32 and 0.08. These are development heuristics, not probabilities. A similar word can occur for unrelated reasons. Always inspect the source.

## Privacy and cost

Model inference runs locally on the CPU. A matcher retains up to 4,096 short inputs and their embeddings in memory. Call `clear_cache()` when changing sensitive projects. The matcher does not write embeddings to SQLite. Candidate output can contain source fragments. Other components, including a host assistant or upstream OCR service, have their own privacy policies.

Use the same matcher for repeated requests. Model startup and the first lookup of each new fragment add latency. Keep the feature disabled when speed matters more than reviewing extra candidates.
