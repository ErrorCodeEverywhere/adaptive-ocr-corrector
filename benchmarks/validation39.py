"""0.39 measures a frozen 0.38 reader. Rebuild bilingual reports from aggregate counts."""
from html import escape
from pathlib import Path
import json

SIZES = ("100", "75", "50", "all")
MODES = ("glm", "qwen", "pad", "prior", "current")
GROUPS = ("paper", "r", "http", "dual", "grid")
COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
INK = (COLORS["glm"], COLORS["qwen"], "#9BCCFF", "#FFD075", "#68ECD1")


def rows(d, group="all", size="all"):
    return [d["groups"][group][k][size] for k in MODES]


def validate(data):
    if data["version"] != "0.39.0a1" or data["tested"] != "0.38.0a1":
        raise ValueError("Validation and recognition versions must remain distinct")
    if data["verified"]["images"] != 1500 or data["verified"]["timed"] != 150:
        raise ValueError("Invalid coverage")
    for group, configs in data["groups"].items():
        count = 500 if group == "all" else 300 if group == "prose" else 100
        for key in MODES:
            series = configs[key]
            for size in SIZES:
                r = series[size]
                if r["images"] != count * (3 if size == "all" else 1) or r["timed"] * 10 != r["images"]:
                    raise ValueError("Mismatched input or timing sample")
                if not 0 < r["seconds"] < 86400 or not 0 < r["median_ms"] <= r["p95_ms"]:
                    raise ValueError("Invalid timing")
                if r["better"] + r["worse"] > r["images"] or r["strict_exact"] > r["images"]:
                    raise ValueError("Invalid paired count")
                if r["review_right"] + r["review_wrong"] != r["review"]:
                    raise ValueError("Inconsistent review flags")
                if r["new_wrong"] > r["initially_correct"] or r["lost_exact"] > r["strict_exact"]:
                    raise ValueError("Invalid harm count")
                now = configs["current"][size]
                if r["strict"] + r["new_wrong"] - r["fixed"] + r["new_insert"] - r["removed_insert"] != now["strict"]:
                    raise ValueError("Edit accounting failed")
                for name in ("strict_n", "alpha_n", "digits_n", "symbol_n"):
                    if r[name] != now[name] or not r["strict_n"]:
                        raise ValueError("Unpaired reference counts")
                for name, v in r.items():
                    if name in ("seconds", "median_ms", "p95_ms"):
                        continue
                    if type(v) is not int or v < 0:
                        raise ValueError("Invalid count")
                    if size == "all" and v != sum(series[k][name] for k in SIZES[:3]):
                        raise ValueError("Scale totals disagree")
                    if group in ("all", "prose"):
                        groups = GROUPS if group == "all" else GROUPS[:3]
                        if v != sum(data["groups"][g][key][size][name] for g in groups):
                            raise ValueError("Source totals disagree")
    if set(data["groups"]) != set(("all","prose",*GROUPS)):
        raise ValueError("Missing source group")
    if rows(data)[-1]["strict_n"] != 134599 * 3:
        raise ValueError("Wrong corpus")
    return data


def rate(row, key="strict"):
    return 1 - row[key] / row[key+"_n"]


def labels(zh):
    return (("GLM-OCR 原图", "Qwen3-VL-2B 原图", "GLM 放大加边", "0.37 按需", "0.38 按需") if zh else
            ("GLM-OCR direct", "Qwen3-VL-2B direct", "GLM 2× + border", "0.37 smart", "0.38 smart"))


def group_labels(zh):
    return (("论文 PDF", "R 手册", "HTTP 规范", "双栏排版", "物理常数表") if zh else
            ("Research PDFs", "R manual", "HTTP specification", "Two columns", "Constants tables"))


def chart(d, zh, mobile):
    w, h = (420, 942) if mobile else (960, 742)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102337"/>']

    def text(x, y, s, size=14, color="#CCDBF2", bold=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-weight="{bold}" font-size="{size}" text-anchor="{anchor}">{escape(s)}</text>')

    def line(y):
        out.append(f'<path d="M16 {y} H{w-16}" stroke="#405976"/>')

    text(16, 34, "0.39 · 英文 OCR 独立验证" if zh else "0.39 · Independent English OCR test", 20, "white", 700)
    text(16, 60, "500 个新区域 · 134,599 字符 × 3 档" if zh else "500 new crops · 134,599 characters × 3 sizes", 15)
    text(16, 83, "含大小写和符号 · 只忽略空白 · 满条 100%" if zh else "Case and symbols count. Full bar = 100%.", 14)
    line(99)
    start = 10 if mobile else 216
    step = (w-start-10)/4
    for i, s in enumerate(("100%", "75%", "50%", "合计" if zh else "All")):
        text(start+(i+.5)*step, 124, s, 14, "#D1E3FA", 700, "middle")
    for j, (key, label, color) in enumerate(zip(MODES, labels(zh), INK)):
        y = 150 + j*(73 if mobile else 43)
        text(16, y+4, label, 15, color, 700)
        for i, size in enumerate(SIZES):
            acc = rate(d["groups"]["all"][key][size])
            x, base = start+(i+.5)*step, y+(30 if mobile else 3)
            text(x, base, f"{acc:.2%}", 15, "white", 700, "middle")
            for frac, ink in [(1, "#39516B"), (acc, color)]:
                out.append(f'<rect x="{x-.43*step}" y="{base+8}" width="{max(0,frac)*.86*step:.4f}" height="6" rx="3" fill="{ink}"/>')
    t = 513 if mobile else 364
    line(t)
    text(16, t+28, "按来源看三档合计" if zh else "Accuracy by source, all sizes", 16, "white", 700)
    offset = 146 if mobile else 304
    step = (w-offset-12)/3
    for j, label in enumerate(("放大加边", "0.37", "0.38") if zh else ("GLM 2×", "0.37", "0.38")):
        text(offset+step*(j+.5), t+54, label, 14, INK[j+2], 700, "middle")
    for i, (g, name) in enumerate(zip(GROUPS, group_labels(zh))):
        y=t+82+i*(32 if mobile else 29)
        text(16,y,name,13 if mobile else 15)
        for j, r in enumerate(rows(d,g)[2:]):
            text(offset+step*(j+.5), y, f"{rate(r):.2%}", 14, INK[j+2], 700,"middle")
    line(t+232)
    y=t+261
    text(16, y, "实测用时 · 150 张 · 预热后" if zh else "Warm time · 150 images · no reuse", 16, "white", 700)
    for i,(label, r, color) in enumerate(zip(labels(zh), rows(d), INK)):
        col, row = (i%2, i//2) if mobile else (i,0)
        x=16+col*(202 if mobile else 187)
        text(x,y+25+43*row,label,13,color,700)
        text(x,y+44+43*row,f'{r["seconds"]:.2f} s',15,"white",700)
    text(16,h-17,"0.39 沿用 0.38 识别逻辑。双栏和表格为重新排版。" if zh else
         "0.39 tests 0.38. Columns and tables were typeset for this test.",12)
    return "\n".join(out+["</svg>", ""])


def header(d, zh):
    tag = "zh-CN" if zh else "en"
    a,b,c,e,f=rows(d)
    alt = ("英文含符号正确率" if zh else "English accuracy including symbols") + f" · 0.37 {rate(e):.2%} → 0.38 {rate(f):.2%}"
    message = ("0.39 沿用 0.38 识别逻辑。300 个论文和技术文档区域来自原始页面，另有 200 个重新排版的双栏和表格区域。多出的 HTML 标签计入错误。"
               if zh else "0.39 tests the unchanged 0.38 reader on 300 original PDF and web crops and 200 newly typeset layouts. Extra HTML tags count as errors.")
    link = ("[分项、速度与限制](benchmarks/validation39.md) · [历史对比](#ocr-效果对比)" if zh else
            "[Breakdown, speed and limitations](benchmarks/validation39.md) · [Earlier results](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->", "<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/validation39-{tag}-mobile.svg">',
        f'  <img src="benchmarks/validation39-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>", "", message, "", link, "<!-- ocr-chart:end -->"])


def summary(d, zh):
    lines = ["### 0.39 · 冻结版本的独立验证" if zh else "### 0.39 · Frozen-reader evaluation","",
             ("同批 500 个英文区域，各测三个尺寸。按参考字符数加权。计时另取预先抽定的 150 张图，轮换顺序，不复用模型输出。"
              if zh else "Each of the 500 English regions appears at three sizes. Character counts weight the scores. Timings use 150 prespecified images with rotating execution order and no reused calls."), "",
             "| 读取方式 | 含符号 | 仅英数 | 全对图片 / 1,500 | 中位毫秒 | P95 毫秒 |" if zh else
             "| Reader | With symbols | Alphanumeric | Exact / 1,500 | Median ms | P95 ms |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, r in zip(labels(zh), rows(d)):
        lines.append(f'| {name} | {rate(r):.3%} | {rate(r,"alpha"):.3%} | {r["strict_exact"]} | {r["median_ms"]:.1f} | {r["p95_ms"]:.1f} |')
    lines += ["","[Methods / 方法](benchmarks/validation39.md) · [Counts / 计数](benchmarks/validation39.json)", ""]
    return "\n".join(lines)
