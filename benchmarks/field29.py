"""Render held-out field results. The new queue does not change OCR text."""
from pathlib import Path
import runpy

base = runpy.run_path(str(Path(__file__).with_name("transfer26.py")))
ENGINES = base["ENGINES"]
SCALES = base["SCALES"]
rate = base["rate"]


def validate(data):
    for e in ENGINES:
        for scale in SCALES:
            row = data[e][scale]
            if row["n"] != (39978 if scale == "all" else 13326):
                raise ValueError("Inconsistent field denominator")
            if any(type(row[k]) is not int or not 0 <= row[k] <= row["n"] for k in "NBTF"):
                raise ValueError("Invalid OCR distance")
        for k in "NBTF":
            if sum(data[e][s][k] for s in SCALES[:-1]) != data[e]["all"][k]:
                raise ValueError("Nonadditive field results")
    return data


def chart(data, zh, mobile):
    return base["chart"](data, zh, mobile, field=True)


def header(data, zh):
    tag = "zh-CN" if zh else "en"
    alt = "原生、放大加边、0.28 未学习、0.29 复核后" if zh else "Native, padded 2×, 0.28 cold, 0.29 after review"
    for e,name in ENGINES.items():
        alt += " · " + name + " " + " / ".join(rate(data[e]["all"], k) for k in "NBTF")
    note = ("学习后，两款引擎在新页面上的自动正确率均未提高。Tesseract.js 在 6 个新位置提示了同一种错拼。建议仍需核对原图。"
            if zh else "Feedback did not improve automatic accuracy on new pages. Tesseract.js flagged six occurrences of one recurring error for a person to verify.")
    link = ("[条件与限制](benchmarks/field29.md) · [历次正确率](#ocr-效果对比)" if zh else
            "[Study design](benchmarks/field29.md) · [Earlier comparisons](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/field29-{tag}-mobile.svg">',
        f'  <img src="benchmarks/field29-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data, zh):
    lines = ["### 0.29 · 跨页面验证" if zh else "### 0.29 · Feedback across pages","",
             "| 引擎 | 尺寸 | 原生 | 放大加边 | 0.28 未学习 | 0.29 复核后 |" if zh else
             "| Engine | Size | Native | Padded 2× | 0.28 cold | 0.29 after review |",
             "|---|---|---:|---:|---:|---:|"]
    for e,name in ENGINES.items():
        for size in SCALES:
            label=("合计" if zh else "All") if size=="all" else size+"%"
            lines.append("| "+" | ".join([name,label]+[rate(data[e][size],k) for k in "NBTF"])+" |")
    lines+=["",("后两列在放大加边后执行项目复核及通用清理。每款最多模拟检查 20 条，GLM-OCR 只有 16 条候选。两版在相同预算下输出一致。每档 13,326 个英数参考字符。"
               if zh else "Both final columns use padded 2× inputs, project review and general cleanup. The simulated review budget was 20 per engine. GLM-OCR supplied 16 candidates. Versions tied at matched budgets. Each size contains 13,326 alphanumeric characters."),"",
            "[Method / 实验方法](benchmarks/field29.md) · [Python / Skill](skills/ocr-context-corrector/references/plan.md)"]
    return "\n".join(lines)
