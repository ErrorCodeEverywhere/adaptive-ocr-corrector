# Check a few English spellings first

Use the ranked queue when you have time to check only a few items. It prioritizes single English words that [precision mode](precision.md) withheld. Each item retains its record ID and original text offsets. It changes no text and saves no feedback.

~~~python
from adaptive_ocr import ProjectContext

records = [
    {"id": "a", "text": "station dalrnora inland"},
    {"id": "b", "text": "station dalrnora western"},
    {"id": "c", "text": "station dalmora western"},
]

with ProjectContext("places", engine="one") as model:
    # Example of an earlier, independently checked correction.
    model.learn("dalrnora", "dalmora", cues=["station"], source="image")
    first, = model.rank_conflicts(records, limit=1)
    assert (first.record_id, first.raw, first.proposed) == ("b", "dalrnora", "dalmora")
    assert "same-context-alternative" in first.reasons
    assert model.describe()["confirmed"] == 1
~~~

Record C contains the alternative spelling between the same two words as B. This puts B ahead of A. Several images can repeat the same mistake. Check the original image before deciding. No scores are probabilities.

## Review and feedback

1. Choose stable, unique lowercase record IDs. Supply original OCR text and optional half-open `protected_spans`. Excluded spans cannot support another proposal. Keep each OCR engine and project in its own context.
2. Use `limit=5`, `10` or `20` for a short list. The budget applies to individual occurrences. The older `select_reviews` groups similar questions and also considers dictionary matches. The two queues serve different tasks.
3. Inspect `record_id`, `start`, `end`, `raw`, `proposed` and `reasons`. A missing proposal calls for independent judgment. Skip unresolved cases. If two readings of one screen recur, do not treat them as independent confirmations.
4. Only when the user requests learning and the reading is verified, call `model.confirm(item, actual, source="user")` for a user answer or use `source="image"` for independent image verification. Pass `item.raw` to confirm the original. Keep the returned ID for `model.retract(uid)`. A confirmation is stored once and can affect later reviews with matching cues. Rebuild the queue after feedback.

An in-memory project disappears when closed. For persistent projects, use a private database. The following command reads a JSON array like the one above with an existing local project. Omit the database argument for a temporary project. Without any catalog or verified corrections, this queue may be empty.

~~~sh
python scripts/active.py records.json --project places --engine one --db project.db --conflicts --limit 5
~~~

Installed CLI users can replace `python scripts/active.py` with `adaptive-ocr-active`. Use `--conflicts` again if confirming an item from this queue. The CLI checks the current batch and limit before accepting its ID. See the [active learning guide](active.md) for feedback options.

## 中文使用说明

将同一项目、同一引擎的识别文本组成一批，用 `rank_conflicts` 选取最值得先看的 5、10 或 20 个英文单词。示例中，B 和 C 的左右提示词相同，C 提供了另一种拼法，所以 B 排在 A 前面。排序分数只表示优先级。请核对原图，证据不足时跳过。

每个候选都保留原始位置。排序不会修改文字或写入学习记录。用户要求学习且已确认结果时才调用 `confirm`。保留原文可传入 `item.raw`。纠错记录可能影响后续相似语境。需要撤回时使用返回的 ID，确认或撤回后重新生成队列。数据库含明文，请保存在私有目录。
