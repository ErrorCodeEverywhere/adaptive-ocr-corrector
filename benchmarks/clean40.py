"""Rebuild the bilingual comparison of fresh reads and saved-call replay."""
from html import escape
from pathlib import Path
import json

SIZES = ("100", "75", "50", "all")
MODES = ("glm", "qwen", "pad", "old", "current")
COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
INK = (COLORS["glm"], COLORS["qwen"], "#9BCCFF", "#FFD075", "#68ECD1")


def rate(row):
    return 1 - row["errors"]/row["n"]


def validate(d):
    if d["version"] != "0.40.0a1":
        raise ValueError("Unexpected release")
    for batch, counts in (("live", {"all":54,"prose":30,"grid":18,"literal":6}),
                          ("regression", {"all":500,"prose":300,"grid":100,"dual":100})):
        for group,count in counts.items():
            for k in (*MODES, "strict"):
                rows=d[batch][group][k]
                for size in SIZES:
                    row=rows[size]
                    if row["images"] != count*(3 if size=="all" else 1) or row["n"] < 1:
                        raise ValueError("Wrong number of inputs")
                    if (batch=="live" and k!="strict") != (row["seconds"]>0):
                        raise ValueError("Timing must come from live reads")
                    if row["review"] != row["unnecessary"]+row["caught"] or row["images"] != row["exact"]+row["missed"]+row["caught"]:
                        raise ValueError("Wrong review counts")
                    current=d[batch][group]["current"][size]
                    if row["n"] != current["n"] or (k=="strict" and (row["errors"]!=current["errors"] or row["review"]<current["review"])):
                        raise ValueError("Reference or strict-mode mismatch")
                    for name,v in row.items():
                        if name in ("seconds","median_ms","p95_ms"):
                            continue
                        if type(v) is not int or v<0:
                            raise ValueError("Bad count")
                        if size=="all" and v!=sum(rows[s][name] for s in SIZES[:-1]):
                            raise ValueError("Size totals disagree")
                        if group=="all" and v!=sum(d[batch][g][k][size][name] for g in counts if g!="all"):
                            raise ValueError("Source totals disagree")
    return d


def labels(zh):
    return (("GLM-OCR 原图", "Qwen3-VL-2B 原图", "GLM 放大加边", "0.39 按需", "0.40 按需") if zh else
            ("GLM-OCR direct", "Qwen3-VL-2B direct", "GLM 2× + border", "0.39 smart", "0.40 smart"))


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

    text(16, 34, "0.40 · 表格文字与复核" if zh else "0.40 · Table text and review", 20, "white", 700)
    text(16, 60, "54 个新区域 · 162 张图 · 英文字符正确率" if zh else "54 new regions · 162 images · English accuracy", 15)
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
            acc = rate(d["live"]["all"][key][size])
            x, base = start+(i+.5)*step, y+(30 if mobile else 3)
            text(x, base, f"{acc:.2%}" if acc >= 0 else "0%*", 15, "white", 700, "middle")
            for frac, ink in [(1, "#39516B"), (acc, color)]:
                out.append(f'<rect x="{x-.43*step}" y="{base+8}" width="{max(0,frac)*.86*step:.4f}" height="6" rx="3" fill="{ink}"/>')
    t = 513 if mobile else 364
    line(t)
    text(16, t+28, "按来源看三档合计 · 新旧分列" if zh else "By source · all sizes pooled", 16, "white", 700)
    offset = 146 if mobile else 304
    step = (w-offset-12)/3
    for j, label in enumerate(("放大加边", "0.39", "0.40") if zh else ("GLM 2×", "0.39", "0.40")):
        text(offset+step*(j+.5), t+54, label, 14, INK[j+2], 700, "middle")
    names = ("新正文 · 90", "新表格 · 54", "代码原文 · 18", "旧组回放 · 1500", "旧表格 · 300") if zh else ("Prose · 90","Tables · 54","Literal code · 18","Replay · 1500","Old tables · 300")
    for i, (g, name) in enumerate(zip(("prose","grid","literal","all","grid"), names)):
        batch = "live" if i < 3 else "regression"
        y=t+82+i*(32 if mobile else 29)
        text(16,y,name,13 if mobile else 15)
        for j, r in enumerate(d[batch][g][k]["all"] for k in MODES[2:]):
            text(offset+step*(j+.5), y, f"{rate(r):.2%}", 14, INK[j+2], 700,"middle")
    line(t+232)
    y=t+261
    text(16, y, "实测用时 · 162 张 · 预热后" if zh else "Warm time · 162 images · no reuse", 16, "white", 700)
    for i,(label, r, color) in enumerate(zip(labels(zh), [d["live"]["all"][k]["all"] for k in MODES], INK)):
        col, row = (i%2, i//2) if mobile else (i,0)
        x=16+col*(202 if mobile else 187)
        text(x,y+25+43*row,label,13,color,700)
        text(x,y+44+43*row,f'{r["seconds"]:.2f} s',15,"white",700)
    text(16,h-17,"* Qwen 半尺寸出现重复输出，错误率 152.05%，图示下限为 0%。" if zh else
         "* Qwen at 50% repeated text. CER 152.05%. Bar floor 0%.",12)
    return "\n".join(out+["</svg>", ""])


def header(d, zh):
    tag = "zh-CN" if zh else "en"
    a,b=(d["live"]["all"][k]["all"] for k in ("old","current"))
    alt=("新图含符号正确率" if zh else "Fresh accuracy including symbols")+f" · 0.39 {rate(a):.2%} → 0.40 {rate(b):.2%}"
    message=("0.40 为有表格线的完整 HTML 表格提供纯文本预览。原始读数保留。普通单段文字减少复核提示，也可能漏掉错误。逐字核对时可启用 `--strict-review`。"
             if zh else "0.40 offers plain text for complete HTML tables with visible row rules and keeps the original reading. Fewer review flags on simple paragraphs can hide errors. Use `--strict-review` to keep single-region warnings.")
    link=("[实测、回放与漏报](benchmarks/clean40.md) · [历次结果](#ocr-效果对比)" if zh else
          "[Live tests, replay and missed errors](benchmarks/clean40.md) · [Earlier results](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/clean40-{tag}-mobile.svg">',
        f'  <img src="benchmarks/clean40-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",message,"",link,"<!-- ocr-chart:end -->"])


def summary(d, zh):
    lines=["### 0.40 · 表格文字与复核" if zh else "### 0.40 · Table text and review","",
           ("新组使用同一批来源中的新内容。旧组回放沿用 0.39 的模型读数。漏报按存在字符差异但未提示复核的图片计算。"
            if zh else "New crops use new content from the same source families. Replay uses saved 0.39 calls. Missed counts images with a character difference and no review flag."),"",
           "| 组别 | 版本 | 含符号正确率 | 全对图片 | 提示复核 | 全对仍提示 | 漏报 |" if zh else
           "| Set | Version | Accuracy | Exact | Flagged | Exact but flagged | Missed |",
           "|---|---|---:|---:|---:|---:|---:|"]
    for group,name in zip(("live","regression"),("新实测" if zh else "Live","旧回放" if zh else "Replay")):
        for k,label in zip(("old","current","strict"),("0.39","0.40","0.40 严格" if zh else "0.40 strict")):
            r=d[group]["all"][k]["all"]
            lines.append(f'| {name} | {label} | {rate(r):.3%} | {r["exact"]}/{r["images"]} | {r["review"]} | {r["unnecessary"]} | {r["missed"]} |')
    return "\n".join(lines+["","[Method / 方法](benchmarks/clean40.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#table-text-and-review)",""])
