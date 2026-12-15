# Guarded English project review · 保守项目校对

This experimental option only affects ProjectContext.review and the project CLI. It does not change the default image pipeline, write feedback, or teach an OCR model. A matching context can still be ambiguous. Compare proposed edits against the source before recording a correction.

The original input stays in raw. Inspect project_text for vocabulary changes, text for the subsequent document review, edits for proposed replacements and conflicts for withheld alternatives. The guard keeps valid words in the English lexicon, case-only changes, and unconfirmed names for review. It can miss a correctable mistake or accept a wrong previously confirmed pair.

~~~py
from adaptive_ocr import ProjectContext

with ProjectContext("example", engine="local") as project:
    project.refresh("./trusted", files=["glossary.json"])
    result = project.review("Open the district Aetherlon.",
                            guarded=True, active_transfer=True)
    print(result.raw, result.project_text, result.conflicts)
~~~

~~~sh
adaptive-ocr-project scan.txt --project demo --root ./trusted --guarded --active-transfer
~~~

Only pass verified local resources. For a standalone Skill, use `python scripts/project.py` with the same arguments. Without a persistent database this is a temporary context. See [project sources](project.md) for feedback and storage.

本选项只影响英文项目校对。默认流程不变，不会自动写入学习记录。传入可信词库，在调用 ProjectContext.review 时加 guarded=True，或使用 --guarded。原文位于 raw，项目校对预览位于 project_text，后续通用复核结果位于 text。被拦下的候选在 conflicts 中。上下文相似时，已确认的错词也可能是另一个合法名称。重要内容应回看图片再确认。
