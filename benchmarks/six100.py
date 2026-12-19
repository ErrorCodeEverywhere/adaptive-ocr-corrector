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
    tag = "zh-CN" if zh else "en"
    alt = "1.0.0 六引擎英文字符正确率" if zh else "1.0.0 character accuracy across six OCR engines"
    url = "https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/01-adaptive-ocr-1.0.0rc4-full-win-x64.zip"
    button = (f"**[Windows x64 安装与选择](#如何安装)** · [项目学习](installer/LEARNING.md#用自己的词校对) · [旧版 RC4 Full Package]({url})"
              if zh else f"**[Windows x64 setup and options](#how-to-install)** · [Learning](installer/LEARNING.md) · [Earlier RC4 Full Package]({url})")
    windows = data["results"]["windows"]["all"]["full"]["50"]
    note = (f"**1.0.0 验收包实测** · 2026 年 12 月 17 日。Windows OCR 在 48 张半尺寸图上的字符正确率为 **{rate(windows):.2%}**。开发版在同组调试图上达到 **97.52%**，在 200 张独立渲染的半尺寸英文图上达到 **96.06%**，其中 78 张全对。1.0.0 尚未发布，上方下载链接指向 1.0.0rc4。"
            if zh else f"**1.0.0 handoff tested on 17 December 2026.** Windows OCR scored **{rate(windows):.2%}** at half size. The development build scored **97.52%** on the same 48 tuning images and **96.06%** on 200 separately rendered English images at half size. Of these, 78 were exact. The download above is 1.0.0rc4. The tested 1.0.0 build is unreleased.")
    links = ("[方法、耗时与 Windows 小字测试](benchmarks/six100.md) · [RC1 回归](benchmarks/rc1.md) · [历次结果](#ocr-效果对比)"
             if zh else "[Methods, timings and Windows small text](benchmarks/six100.md) · [RC1 regression](benchmarks/rc1.md) · [Previous results](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->", f"# Adaptive OCR Corrector v{version}", "", button, "", "<picture>",
                      f'  <source media="(max-width: 600px)" srcset="benchmarks/six100-{tag}-mobile.svg">',
                      f'  <img src="benchmarks/six100-{tag}.svg" width="100%" alt="{alt}">',
                      "</picture>", "", note, "", links, "<!-- ocr-chart:end -->"])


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
