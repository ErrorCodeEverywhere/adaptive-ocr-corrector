# Review a new project

Use `plan_reviews` when the project has little or no feedback. It shows individual English [precision conflicts](queue.md) first. If space remains, it adds [active review](active.md) questions about other spellings. You can still call either queue separately.

~~~python
from adaptive_ocr import ProjectContext

records = [
    {"id": "screen-a", "text": "The folder is enpty. Check the danaged file."},
    {"id": "screen-b", "text": "The list is enpty."},
]
with ProjectContext("docs", engine="one") as model:
    items = model.plan_reviews(records, limit=5)
    assert items[0].raw == "enpty"
    assert items[0].reasons[0] == "discovery"
    assert model.describe()["confirmed"] == 0
~~~

From the repository root, run the installed command or the bundled Skill script.

~~~sh
adaptive-ocr-active examples/active.json --project docs --engine one --plan --limit 5
python skills/ocr-context-corrector/scripts/active.py examples/active.json --project docs --engine one --plan --limit 5
~~~

* The limit is shared across both sources. The first reason identifies the source. `precision` marks an individual occurrence. `discovery` represents a group of similar readings. Scores are local to each source. Keep the returned order.
* Check the image at the recorded location before accepting a proposal. A missing proposal means the reviewer needs to supply a reading. A dictionary neighbor can be a bad match for a technical term, identifier or uncommon name. Use `protected_spans` for exact strings.
* No answer is saved when building the list. With explicit authorization and an independently verified reading, use `model.confirm(item, actual, source="user")` or the existing CLI confirmation flow with `--plan`, the same input and the same limit. Use the returned ID to retract mistakes. Refresh the list after each confirmation. Keep your database private.

## 中文说明

新项目没有学习记录时，可先用 `--plan`。程序优先列出严格模式暂缓的英文拼写，再用其他疑似错词补足剩余名额。第一项原因标记候选来源，两类分数不能直接比较。没有合适的词时，实际返回数会少于上限。

请对照原图逐项核实。技术名词、代码和少见名称可能拼写正确。生成列表不会自动接受建议或写入数据库。用户明确要求保存且已经核实后，再执行确认操作。
