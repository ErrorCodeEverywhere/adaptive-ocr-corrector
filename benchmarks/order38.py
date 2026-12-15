"""Render 0.38 comparisons from paired totals, with no OCR dependencies."""
import json
from html import escape
from pathlib import Path

SIZES = ("100", "75", "50", "all")
MODES = ("glm", "qwen", "whole", "prior", "current")
COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
INK = (COLORS["glm"], COLORS["qwen"], "#91CCFA", "#FFBD75", "#61E5C3")


def validate(data):
    if data["version"] != "0.38.0a1":
        raise ValueError("Wrong version")
    for key, count in (("fresh", 32), ("old", 33), ("new", 27), ("hold", 16), ("tech", 12), ("final", 16)):
        group = data[key]
        for mode in MODES if key == "fresh" else MODES[3:]:
            rows = group[mode]
            for size in SIZES:
                row = rows[size]
                if row["images"] != count * (3 if size == "all" else 1):
                    raise ValueError("Unexpected batch size")
                if not 0 < row["seconds"] < 86400 or row["calls"] < row["images"]:
                    raise ValueError("Invalid timings or calls")
                for k, value in row.items():
                    if k == "seconds":
                        continue
                    if type(value) is not int or value < 0:
                        raise ValueError("Invalid count")
                    if k.endswith("_n") and value != group["prior"][size][k]:
                        raise ValueError("Unpaired references")
                    if size == "all" and value != sum(rows[s][k] for s in SIZES[:3]):
                        raise ValueError("Inconsistent totals")
                if not row["alpha_n"] or not row["strict_n"]:
                    raise ValueError("Empty denominator")
                if row["strict_better"]+row["strict_worse"] > row["images"]:
                    raise ValueError("Invalid paired counts")
                if key == "fresh" and sum(row[k] for k in ("ok", "reversed", "unknown")) != row["images"]*3//8:
                    raise ValueError("Incomplete column checks")
    return data


def accuracy(row, key="strict"):
    return 1 - row[key] / row[key+"_n"]


def labels(zh):
    return (("GLM-OCR 原图", "Qwen3-VL 原图", "0.35 整图", "0.37 按需", "0.38 按需") if zh else
            ("GLM-OCR direct", "Qwen3-VL direct", "0.35 whole", "0.37 smart", "0.38 smart"))


def chart(data, zh, mobile):
    w, h = (420, 738) if mobile else (940, 566)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102237"/>']

    def text(x, y, s, size=14, color="#CBDEEF", bold=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{bold}" text-anchor="{anchor}">{escape(s)}</text>')

    def line(y):
        out.append(f'<path d="M16 {y} H{w-16}" stroke="#405976"/>')

    text(16, 34, "0.38 · 英文页面正确率" if zh else "0.38 · English page accuracy", 21, "white", 700)
    text(16, 60, "32 个新页面 · 三档共 96 张图" if zh else "32 new pages · 96 images across three sizes", 15)
    text(16, 83, "保留大小写和标点符号，仅忽略空白" if zh else "Case and symbols count. Whitespace is ignored.")
    line(99)
    start = 10 if mobile else 210
    step = (w-2*start)/4 if mobile else (w-start-16)/4
    for i, s in enumerate(("100%", "75%", "50%", "合计" if zh else "All")):
        text(start+(i+.5)*step, 124, s, 14, "#D1E3FA", 700, "middle")
    for j, (mode, label, color) in enumerate(zip(MODES, labels(zh), INK)):
        y = 150 + j*(75 if mobile else 43)
        text(16, y+4, label, 15, color, 700)
        for i, size in enumerate(SIZES):
            rate = accuracy(data["fresh"][mode][size])
            x, base = start+(i+.5)*step, y+(30 if mobile else 3)
            text(x, base, f"{rate:.2%}", 15, "white", 700, "middle")
            for frac, ink in [(1, "#39516B"), (rate, color)]:
                out.append(f'<rect x="{x-.43*step}" y="{base+8}" width="{max(0,frac)*.86*step:.4f}" height="6" rx="3" fill="{ink}"/>')
    t = h-197
    line(t)
    text(16, t+29, "按需分区 · 同图对比" if zh else "Smart mode · same images", 16, "white", 700)
    a, b = (data["fresh"][k]["all"] for k in MODES[-2:])
    for i, (label, values) in enumerate([
        ("字符错误总数" if zh else "Character edits", [str(r["strict"]) for r in (a, b)]),
        ("左栏末项先于右栏" if zh else "Left tail before right", [str(r["ok"])+"/36" for r in (a, b)]),
        ("两版复测总用时" if zh else "Paired time", [f'{r["seconds"]:.2f} s' for r in (a, b)])]):
        text(16, t+58+26*i, label)
        text(w-16, t+58+26*i, " → ".join(values), 15, "#7DEED1", 700, "end")
    line(t+127)
    text(16, t+153, "满条 100% · 三种尺寸复用同一批页面" if zh else "Full bar = 100%. Each page appears at three sizes.", 13)
    text(16, t+178, "三个版本均可调用 GLM-OCR 与 Qwen3-VL-2B" if zh else "All policies use local GLM-OCR and Qwen3-VL-2B.", 13)
    return "\n".join(out+["</svg>", ""])


def header(data, zh):
    tag = "zh-CN" if zh else "en"
    a, b = (data["fresh"][k]["all"] for k in MODES[-2:])
    alt = ("含符号正确率" if zh else "Symbol-inclusive accuracy") + f" · 0.37 {accuracy(a):.2%} → 0.38 {accuracy(b):.2%}"
    message = ("0.38 先找跨栏标题下的分隔，再按栏读取。表格预览保留原始读数。重要数值仍需对照原图。"
               if zh else "0.38 looks below spanning headings for a column break and preserves raw readings behind table previews. Verify critical numbers against the image.")
    message += (" 综合组 96 张图，首轮为 99.22%，完善公式预览后复测为 99.36%。另测 48 张表格，两版均为 99.79%。"
                if zh else " On 96 images, the first run scored 99.22% and the rerun with improved formula handling scored 99.36%. Both versions scored 99.79% on 48 additional table images.")
    link = ("[测试方法与局限](benchmarks/order38.md) · [历次对比](#ocr-效果对比)" if zh else
            "[Methods and limitations](benchmarks/order38.md) · [Past comparisons](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->", "<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/order38-{tag}-mobile.svg">',
        f'  <img src="benchmarks/order38-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>", "", message, "", link, "<!-- ocr-chart:end -->"])


def summary(data, zh):
    lines = ["### 0.38 · 跨栏顺序与表格符号" if zh else "### 0.38 · Column order and table symbols", "",
             ("主指标仅忽略空白。英数指标沿用旧版规则。新组有 12 页双栏、8 页表格、4 页保留字面符号的示例和 8 页 Git 手册摘录。"
              if zh else "The primary score ignores whitespace only. The earlier alphanumeric score appears separately. The new set has 12 two-column pages, eight tables, four literal examples and eight Git manual excerpts."), "",
             "| 读取方式 | 含符号 | 仅英数 | 含符号错误数 | 调用 | 总秒数 |" if zh else
             "| Reading | With symbols | Alphanumeric | Edits incl. symbols | Calls | Seconds |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, k in zip(labels(zh), MODES):
        r = data["fresh"][k]["all"]
        lines.append(f'| {name} | {accuracy(r):.3%} | {accuracy(r,"alpha"):.3%} | {r["strict"]} | {r["calls"]} | {r["seconds"]:.2f} |')
    lines.extend(["", "[Method / 方法](benchmarks/order38.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting)", ""])
    return "\n".join(lines)
