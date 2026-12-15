"""Render the 0.27 name-collision evaluation, keeping 0.26 on its own corpus."""
from pathlib import Path
import runpy

previous = runpy.run_path(str(Path(__file__).with_name("transfer26.py")))
ENGINES, SCALES, rate = (previous[k] for k in ("ENGINES", "SCALES", "rate"))


def validate(data):
    for engine in ENGINES:
        rows = data[engine]
        for scale in SCALES:
            row = rows[scale]
            if row["n"] != (68436 if scale == "all" else 22812):
                raise ValueError("Wrong size for name collision trial")
            if not all(type(row[m]) is int and 0 <= row[m] <= row["n"] for m in "NBTP"):
                raise ValueError("Invalid name collision distance")
        for key in "NBTP":
            if rows["all"][key] != sum(rows[scale][key] for scale in SCALES[:-1]):
                raise ValueError("Inconsistent name collision total")
    return data


def chart(data, zh, mobile):
    return previous["chart"](data, zh, mobile, precision=True)


def header(data, zh):
    tag = "zh-CN" if zh else "en"
    alt = "原生、放大加边、0.26、0.27 严格模式" if zh else "Native, 2× padded, 0.26, 0.27 precision"
    for e,name in ENGINES.items():
        alt += " · " + name + " " + " / ".join(rate(data[e]["all"], k) for k in "NBTP")
    note = ("在这批合成图上，严格模式避免了旧模式的 78 处误改，也放弃了 12 处正确修改。与放大加边相比，GLM-OCR 持平，Tesseract.js 仅在 50% 小字上有提升。"
            if zh else "On this synthetic set, precision mode prevented 78 false changes and withheld 12 useful ones. It tied enlarged GLM-OCR and improved on enlarged Tesseract.js only at half size.")
    link = ("[实验方法](benchmarks/precision27.md) · [历次正确率对比](#ocr-效果对比)" if zh else
            "[Study design](benchmarks/precision27.md) · [Earlier comparisons](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->", "<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/precision27-{tag}-mobile.svg">',
        f'  <img src="benchmarks/precision27-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>", "", note, "", link, "<!-- ocr-chart:end -->"])


def summary(data, zh):
    lines = ["### 0.27 · 同名冲突与误改" if zh else "### 0.27 · Name collisions and false edits", "",
             "| 引擎 | 尺寸 | 原生 | 放大加边 | 0.26 | 0.27 严格 |" if zh else
             "| Engine | Size | Native | 2× padded | 0.26 | 0.27 precision |",
             "|---|---|---:|---:|---:|---:|"]
    for e, name in ENGINES.items():
        for size in SCALES:
            label = ("合计" if zh else "All") if size == "all" else size+"%"
            lines.append("| " + " | ".join([name, label] + [rate(data[e][size], key) for key in "NBTP"])+" |")
    lines += ["", ("每档 22,812 个英数字符。两个版本都使用放大加边后的文字和同一批模拟纠错记录。结果只计项目校对层。旧版图表使用其他样本，请在同一张表内比较。"
                   if zh else "Each size contains 22,812 letters and digits. Both versions use the same padded 2× readings and simulated corrections. Scores cover project review alone. Older charts use different samples. Compare versions within a table."),
              "", "[Method / 实验方法](benchmarks/precision27.md) · [Python / Skill](skills/ocr-context-corrector/references/precision.md)"]
    return "\n".join(lines)
