# Precision mode for English names

Use this mode for short labels when a wrong change is costly. A good example is a location between its type and its region. Keep the original reading and inspect the image before accepting a change.

~~~python
from adaptive_ocr import ProjectContext

with ProjectContext("places", engine="one") as model:
    # Simulated, independently verified feedback for this example.
    model.learn("dalrnora", "dalmora", cues=["station", "western"], source="image")
    ok = model.review("station dalrnora western", precision=True, language="en")
    assert ok.project_text == "station dalmora western"

    other = model.review("station dalrnora inland module canopy western",
                         precision=True, language="en")
    assert other.project_text == other.raw
    assert other.conflicts[0]["reason"] == "unconfirmed-repeat"
~~~

Precision mode builds on [contextual review](contextual.md). The two English words immediately before and after a proposed single-word change must be distinct cues recorded together for that target in one catalog entry or one confirmed observation. The order may vary. A previous direct correction also needs a matching local feedback cue. Repeating one cue cannot establish a pair. A matching keep still wins.

* Pass `active_transfer=True` as well to consider character changes learned from other words. The two-cue requirement still applies.
* Read `project_text` for project edits alone. The separate `text` field also includes general document cleanup. This gate applies to English single-word proposals. Other scripts and phrases follow existing review rules. Use `protected_spans` to preserve exact strings.
* Check `conflicts` at the original text offsets. A missing pair, cues from another row or a weak repeat can withhold a change. Some errors have no candidate. A blank list cannot guarantee a correct result.
* For sparse labels with just one useful cue, compare the contextual mode before adopting precision mode. Do not combine precision with the guarded option. Defaults have not changed.

With a trusted catalog, run the following from the Skill directory. This command reads local files and uses a temporary project. To use persistent feedback, see the [database example](contextual.md).

~~~sh
python scripts/project.py input.txt --root . --source terms.json --project places --language en --precision --active-transfer
~~~

## 中文提示

名称左右紧邻的两个英文词，必须在同一条词库记录或同一次确认里共同出现。例子中的 `western` 位于另一个名称旁边时，程序会把建议留在 `conflicts` 中。仅有一个提示词的标签可能漏改。请结合原图逐项判断，并用 `project_text` 查看项目层结果。需要从其他词迁移字形规律时，另开 `active_transfer=True`。
