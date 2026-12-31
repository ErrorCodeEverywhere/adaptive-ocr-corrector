"""Read the 1.0.0 handoff measurements independently of the checkout version."""
import csv
import math

COLUMNS = ("raw", "zoom", "page", "full")


def load(path, names):
    results = {key: {"all": {}} for key in names}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key, size, mode = row["engine"], row["scale"], row["mode"]
            if key not in names or row["name"] != names[key] or mode not in (*COLUMNS, "text", "skill"):
                raise ValueError("Unexpected reader or measurement")
            series = results[key]["all"].setdefault(mode, {})
            if size in series or size not in ("100", "75", "50", "all"):
                raise ValueError("Duplicate or unknown scale")
            n = 3 if size == "all" else 1
            counts = {field: int(row[field]) for field in ("images", "n", "errors", "exact", "empty")}
            if (counts["images"] != 48*n or counts["n"] != 9652*n or min(counts.values()) < 0
                    or counts["exact"] + counts["empty"] > counts["images"]
                    or not math.isclose(float(row["acc"]), 100 - 100*counts["errors"]/counts["n"], abs_tol=1e-9)
                    or not 0 < float(row["seconds"]) < 86400):
                raise ValueError("Invalid 1.0.0 measurement")
            series[size] = dict(counts, seconds=float(row["seconds"]))
    for data in results.values():
        if len(data["all"]) != 6:
            raise ValueError("Missing measurement")
        for series in data["all"].values():
            if len(series) != 4:
                raise ValueError("Missing scale")
            for field in series["all"]:
                if not math.isclose(series["all"][field], sum(series[s][field] for s in ("100", "75", "50"))):
                    raise ValueError("Inconsistent scale totals")
    return {"version": "1.0.0", "results": results, "names": names}


def chart(data, zh, mobile, draw):
    title = "1.0.0 · 六引擎英文字符正确率" if zh else "1.0.0 · English OCR accuracy"
    labels = ("原图直读", "仅放大 2×", "Python", "完整流程") if zh else ("Direct", "2× only", "Python", "Full")
    footer = ("完整流程使用 Skill 严格复核和英文校对。" if zh else
              "Full = Skill with strict review and English proofreading.")
    return draw(data, zh, mobile, columns=COLUMNS, headings=labels, title=title, footer=footer)


def rate(row):
    return 1 - row["errors"]/row["n"]


def header(data, zh, version):
    """Render the historical 1.0.0 chart separately from the active README."""
    tag = "zh-CN" if zh else "en"
    title = "历史评测 · 1.0.0" if zh else "Historical benchmarks · 1.0.0"
    return "\n".join(["<!-- ocr-chart:start -->", "# " + title, "",
        "[Current README](README.md) · [中文](README.zh-CN.md) · [Methods](benchmarks/six100.md)", "",
        "<picture>", f'  <source media="(max-width: 600px)" srcset="benchmarks/six100-{tag}-mobile.svg">',
        f'  <img src="benchmarks/six100-{tag}.svg" width="100%" alt="1.0.0 historical six-engine comparison">',
        "</picture>", "<!-- ocr-chart:end -->"])


def summary(data, zh):
    lines = ["### 1.0.0 · 六引擎同图实测" if zh else "### 1.0.0 · Six readers on matched inputs", "",
             ("Python 列为按需分区。完整流程使用独立 Skill、严格复核和英文校对。全对张数和总耗时均按完整流程统计。"
              if zh else "Python uses smart page mode. Full runs the standalone Skill with strict review and English proofreading. Exact counts and total time refer to the full workflow."), "",
             ("| 尺寸 | 引擎 | 原图 | 放大 2× | Python | 完整流程 | 全对 / 48 | 总秒数 |" if zh else
              "| Scale | Reader | Direct | 2× | Python | Full | Exact / 48 | Seconds |"),
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for size in ("100", "75", "50"):
        for key, name in data["names"].items():
            runs = data["results"][key]["all"]
            values = [f"{rate(runs[mode][size]):.3%}" for mode in COLUMNS]
            full = runs["full"][size]
            lines.append("| " + " | ".join([size+"%", name, *values, str(full["exact"]), f'{full["seconds"]:.2f}']) + " |")
    lines.extend(["", "[Methods / 方法](benchmarks/six100.md) · [Data / 数据](benchmarks/six100.csv)"])
    return "\n".join(lines)
