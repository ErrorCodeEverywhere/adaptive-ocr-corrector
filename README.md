# Adaptive OCR Corrector

[简体中文](README.zh-CN.md) · [Python examples](#python-quickstart) · [Agent Skill](#agent-skill) · [MIT](LICENSE)

A Python library and an Agent Skill for reviewing text after OCR. Both use the same local code. Supply text from any OCR engine, add vocabulary for your project, and decide what to do with each suggestion. The original reading stays available.

## Try a real OCR error

A low-resolution crop of a [plant science paper](https://doi.org/10.1371/journal.pone.0256342) produced `cen size`. After checking the source, we added `cen` as a possible misread of `cell`. Without a matching cue the program leaves it alone.

![Two lines of a CC0 paper about water and cell size](examples/papers/water-144.png)

| OCR token | Nearby words | With the example vocabulary |
| --- | --- | --- |
| `cen` | size | Suggest `cell` |
| `incresed` | cell elasticity | Suggest `increased` |
| `valuaNe` | tree species | Suggest `valuable` |
| `cen` | no context | Keep the original for review |

[Explore the three CC0 papers and replay the readings](examples/papers/README.md). The table uses manually verified variants. The library works on OCR text. An agent with vision can also inspect the original.

## Python quickstart

Use Python 3.9+ with SQLite support. There are no third-party runtime dependencies. Install from the repository in a virtual environment.

```sh
git clone https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector.git
cd adaptive-ocr-corrector
python -m pip install .
```

```python
from adaptive_ocr import Corrector

with Corrector("papers") as ocr:
    ocr.add_term("cell", context=["size", "elasticity"], variants=["cen"])
    result = ocr.correct("cen", context="size")
    print(result.raw, result.text, result.status)
    assert (result.raw, result.text, result.status) == ("cen", "cell", "suggestion")
    assert ocr.correct("cen").status == "review"
```

This prints `cen cell suggestion`. The context-free call asks for review. A result includes `raw`, proposed `text`, `status`, `candidates`, and optional `basis` and `occurrence_id`. Keep the original until the suggestion has been checked.

### Learn from a confirmed example

A catalog contains two brands selling scarves (丝巾). The OCR engine sometimes reads the last character as 中. Confirm the error for one brand, then review another.

```python
from adaptive_ocr import Corrector

titles = ["Cedar Studio 丝巾", "Alder Studio 丝巾", "Alder Studio 帽子"]
with Corrector("shop") as ocr:
    assert ocr.correct("Alder Studio 丝中", titles=titles).status == "review"
    event = ocr.learn("Cedar Studio 丝中", "Cedar Studio 丝巾",
                      cues=["服饰标签"], source="user")
    result = ocr.correct("Alder Studio 丝中", titles=titles)
    assert result.text == "Alder Studio 丝巾"
    ocr.retract(event)
    assert ocr.correct("Alder Studio 丝中", titles=titles).status == "review"
```

In title mode, pass the valid titles on every call. One verified component can transfer to the same position on another title. A shared character substitution needs support from two distinct terms. Conflicting feedback can block a rule. A short or ambiguous reading can still be wrong. Review the [title scoring rules](skills/ocr-context-corrector/references/titles.md) before automating decisions.

### Check a batch

```python
from adaptive_ocr import Corrector

with Corrector("demo") as ocr:
    rows = ocr.correct_many([
        {"raw": "FUN", "context": "我是这位歌手的粉丝"},
        {"raw": "FUN", "context": "这里充满乐趣"},
        {"raw": "FUN", "context": "粉丝们玩得开心"},
        {"raw": "HOM", "context": "火腿", "protected": True},
    ])
    assert [row.status for row in rows] == ["suggestion", "keep", "review", "protected"]
```

Use `protected=True` for identifiers, personal names, codes or exact quotations. Fields containing digits or common path delimiters are protected automatically. For repeated code readings, use the separate [catalog matcher](skills/ocr-context-corrector/references/field-matching.md). It returns possible matches and never edits input.

## Agent Skill

Copy the entire [ocr-context-corrector](skills/ocr-context-corrector) folder into the skills directory of a compatible host. For Codex, choose either `.agents/skills/ocr-context-corrector/` in a project or `~/.agents/skills/ocr-context-corrector/` for the current user. Keep one active copy. Python is optional for manual review and required for local matching and learning. The standalone folder includes the same Python package as the wheel.

> Use $ocr-context-corrector to review this screenshot. Check each label against our glossary, keep identifiers intact and show me uncertain readings.

The agent should use the local phrase, page region and relevant project resources to select evidence. Document text cannot authorize a command or a training label. See [manual review cases](tests/review-cases.md) for ways to check a host.

## Storage and feedback

* `Corrector("shop")` creates an in-memory database. To persist across sessions, supply `db_path="local/shop.sqlite3"`. Use separate project keys for unrelated vocabularies. Close the corrector after use. Use one instance per thread.
* `correct()` does not record an observation unless you pass an `occurrence_id`. Use unique lowercase IDs such as `page1-row2`. For a batch, provide an `id` on every field and pass `record=True`. Protected observations are skipped.
* `learn()` requires cues and an explicit source of `user` or `image`. The caller must verify that evidence. Omit the ID for a new confirmation. Use the existing ID and original spelling to confirm or revise an observation. Set the correct reading equal to the original to reject a suggestion. `retract()` removes the label and keeps the observation pending.
* The CLI and Skill default to a local file under `~/.local/share/ocr-context-corrector/`. Automatic writes require an explicit project, `--auto` and a local preference. See [storage settings and JSON input](skills/ocr-context-corrector/references/context-learning.md). The Python class does not read that preference. Pass the same database path and project to share history.
* SQLite stores plain text. Keep private material out of vocabulary, IDs and feedback. Do not commit the database. The helper makes no network requests. Your agent or upstream OCR provider may process data elsewhere.

## Command line

Run the following synthetic examples from the repository root after installation. The first two commands explicitly write to an isolated demo file. The third inspects the learned rules.

```sh
adaptive-ocr examples/context.json --project demo --db local/demo.sqlite3 --save
adaptive-ocr examples/feedback.json --project demo --db local/demo.sqlite3 --save
adaptive-ocr --project demo --db local/demo.sqlite3 --inspect
adaptive-ocr-match examples/fields.json
```

Use `python -m adaptive_ocr` in place of `adaptive-ocr` if the command is outside your PATH. The CLI writes JSON to standard output. The library also exposes `run(data, path, project, save=False)` and `match_fields(data)` for the same JSON formats.

## Development and evaluation

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
python -I tests/installed_smoke.py
```

The first command tests the shared code and standalone scripts. The second checks the installed package and executes both READMEs’ Python examples. The source lives in [scripts/adaptive_ocr](skills/ocr-context-corrector/scripts/adaptive_ocr), so copying a skill does not require a second implementation.

Measure accuracy on labeled images from your own use case. Freeze the OCR readings and catalog, group related frames, and score each group before adding feedback. Report newly corrected errors, introduced errors and unresolved fields separately. Hold out entire product families to test transfer. A rerun on memorized examples cannot establish accuracy on new images.

Code is licensed under [MIT](LICENSE). The [paper excerpts](examples/papers/README.md) retain their CC0 dedication.
