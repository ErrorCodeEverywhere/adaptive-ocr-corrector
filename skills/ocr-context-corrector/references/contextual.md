# Contextual review for English names

Use this opt-in preview when a trusted project catalog contains names with local cues. Keep the source image and raw text available. Treat each proposed spelling as a suggestion.

~~~python
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from adaptive_ocr import ProjectContext

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    terms = [{"term": "dalmora", "cues": ["station", "western"]}]
    (root / "terms.json").write_text(json.dumps(terms), encoding="utf8")
    with ProjectContext("demo", root / "project.db", engine="one") as model:
        model.refresh(root, files=["terms.json"])
        # Stand-ins for two independently verified corrections.
        model.learn("firnwood", "fimwood", cues=["station"], source="image")
        model.learn("surnport", "sumport", cues=["station"], source="image")
        line = "station dalrnora western"
        options = dict(contextual=True, active_transfer=True, language="en")
        result = model.review(line, **options)
        assert result.project_text == "station dalmora western"
        assert result.edits[0].basis == "context-transfer"

        # A distinct place actually uses the spelling dalrnora.
        uid = model.keep("dalrnora", cues=["coastal"], source="image")
        assert model.review("coastal " + line, **options).project_text == "coastal " + line
        assert model.review(line, **options).project_text == result.project_text
        model.retract(uid)
~~~

The example deletes its temporary database on exit. To persist feedback, choose a private path and reuse the same project and engine keys. Store only verified observations. Never train on a suggestion alone. Use a unique occurrence ID for each correction when replaying a batch. A keep counts as an observation and returns its own ID.

* `contextual=True` checks local evidence for recurring English spellings. A single matching cue can suffice after repeated confirmations. Similar names that share the cue can still be confused.
* `active_transfer=True` also considers a directed change seen in at least two other target words. For a new lowercase name, two different nearby words must match cues in one catalog entry. Unseen spellings outside the catalog get no such proposal. The check covers up to four eligible tokens on each side within 70 characters and stops at line breaks and common sentence boundaries.
* Inspect `raw`, `project_text`, `edits` and `conflicts`. The separate `text` field includes document cleanup. An empty conflict list does not certify accuracy. Withhold uncertain edits and use `protected_spans` for sensitive or exact text.
* A keep protects a matching literal if any supplied cue appears in its local segment. Choose a specific cue. Legacy review can treat the same literal as globally protected. Use separate databases for experiments. The contextual and guarded options are mutually exclusive.

For a saved project, the Skill can run the following from its own directory. The command replaces the database's catalog snapshot with the selected file. Use a trusted source and obtain permission before saving data.

~~~sh
python scripts/project.py input.txt --project demo --engine one --root . --source terms.json --save-db project.db --contextual --active-transfer
~~~

## 中文使用提示

示例中的两次确认来自不同词，系统据此学习 `rn → m`。新词必须在项目词库里，还要在附近找到同一词条的两条线索。若用户核实某地确实拼作 `dalrnora`，可以调用 `keep`，并用当地特有的词限定保留范围。用返回的 ID 可撤回这次记录。

只在用户确认或独立核对原图后写入反馈。数据库会保留明文，示例退出时会清理临时目录。正式使用时请为项目选择私有路径，并按引擎隔离记录。命令中的 `--save-db` 会更新词库快照。旧模式可能把保留记录当作全局保护，建议单独建库试用。查看 `project_text`、`edits` 和 `conflicts` 后再决定是否接受建议。
