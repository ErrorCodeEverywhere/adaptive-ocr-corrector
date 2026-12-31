"""Verify and render live engine comparisons separately from cached page readings."""
from html import escape
import json
from pathlib import Path

SIZES = ("100", "75", "50", "all")
PALETTE = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
LIVE = ("live", "windows")


def validate(d):
    if d["version"] != "0.41.0a1":
        raise ValueError("Unexpected version")
    for batch, amount in (("live", 48), ("windows", 48), ("study", 500), ("follow", 54)):
        groups = d[batch]
        sources = set(groups) - {"all", "prose"}
        for group, modes in groups.items():
            for k, rows in modes.items():
                for size in SIZES:
                    r = rows[size]
                    n = amount * (3 if size == "all" else 1)
                    if group == "all" and r["images"] != n:
                        raise ValueError("Wrong cohort size")
                    if r["n"] != modes["now"][size]["n"] or r["n"] < 1:
                        raise ValueError("Different reference text")
                    if (batch in LIVE and r["timed"] != r["images"]) or (r["timed"] > 0) != (r["ms"] > 0):
                        raise ValueError("Wrong timing denominator")
                    if r["miss"] + r["review"] - r["unnecessary"] + r["exact"] != r["images"]:
                        raise ValueError("Review counts do not reconcile")
                    if r["improved"] + r["worse"] > r["images"] or r["miss_alpha"] > r["images"]:
                        raise ValueError("Impossible count")
                    if batch in LIVE and r["images"] != d["live"][group][k][size]["images"]:
                        raise ValueError("Unpaired live run")
                    for key, v in r.items():
                        if key == "ms":
                            continue
                        if type(v) is not int or v < 0:
                            raise ValueError("Invalid count")
                        if size == "all" and v != sum(rows[s][key] for s in SIZES[:3]):
                            raise ValueError("Wrong scale total")
                        if group == "all" and v != sum(groups[g][k][size][key] for g in sources):
                            raise ValueError("Wrong source total")
    return d


def rate(r):
    return 1 - r["errors"]/r["n"]


def chart(d, zh, mobile):
    w, h = (420, 910) if mobile else (940, 735)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Arial, Microsoft YaHei, sans-serif">',
             '<rect width="100%" height="100%" rx="16" fill="#102337"/>']

    def text(x,y,s,size=14,ink="#CCDBF2",bold=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" fill="{ink}" font-weight="{bold}" font-size="{size}" text-anchor="{anchor}">{escape(s)}</text>')

    def line(y):
        parts.append(f'<path d="M16 {y} H{w-16}" stroke="#405976"/>')

    text(16,34,"0.41 · 英文正文和双栏引号" if zh else "0.41 · English prose and quotations",20,"white",700)
    text(16,60,"实测 48 个区域 × 3 档 · 每个引擎 144 张" if zh else "48 regions × 3 sizes · 144 images per engine",15)
    text(16,83,"含大小写和符号 · 仅忽略空白 · 满条 100%" if zh else "Case and symbols count. Full bar = 100%.")
    line(99)
    offset = 10 if mobile else 214
    step = (w-offset-10)/4
    for i,name in enumerate(("100%", "75%", "50%", "合计" if zh else "All")):
        text(offset+(i+.5)*step,124,name,14,"white",700,"middle")
    for j,(batch,name,key) in enumerate([("live","Tesseract.js","tess"),("windows","Windows OCR","windows")]):
        ink = PALETTE[key]
        top = 152+j*(220 if mobile else 154)
        text(16,top,name,17,ink,700)
        for idx,mode in enumerate(("direct","old","now")):
            y = top+29+idx*(61 if mobile else 41)
            title = (("原图直读","0.40 按需","0.41 按需") if zh else
                     ("Direct","0.40 smart","0.41 smart"))[idx]
            color = ("#B6C7DC",ink,"#76ECD5")[idx]
            text(16,y,title,14,color,700)
            for i,s in enumerate(SIZES):
                a=rate(d[batch]["all"][mode][s])
                x,bottom=offset+(i+.5)*step,y+(23 if mobile else 0)
                text(x,bottom,f"{a:.2%}",14,"white",700,"middle")
                for f,c in ((1,"#39516B"),(a,color)):
                    parts.append(f'<rect x="{x-.43*step}" y="{bottom+6}" width="{max(0,f)*.86*step:.5f}" height="5" rx="2" fill="{c}"/>')
    y=583 if mobile else 460
    line(y)
    text(16,y+28,"0.40 → 0.41 · 实测" if zh else "0.40 → 0.41 · Live readings",16,"white",700)
    xs=(200,340) if mobile else (485,791)
    for x,label in zip(xs,("漏报图片","总秒数") if zh else ("Missed errors","Seconds")):
        text(x,y+54,label,13,anchor="middle")
    for j,(batch,name,key) in enumerate([("live","Tesseract.js","tess"),("windows","Windows OCR","windows")]):
        a,b=[d[batch]["all"][m]["all"] for m in ("old","now")]
        line_y=y+80+29*j
        text(16,line_y,name,14,PALETTE[key],700)
        for x,value in zip(xs,(f'{a["miss"]} → {b["miss"]}',f'{a["ms"]/1000:.2f} → {b["ms"]/1000:.2f}')):
            text(x,line_y,value,14,"white",700,"middle")
    line(y+130)
    text(16,y+158,"旧图回放 · GLM-OCR + Qwen" if zh else "Replay · GLM-OCR + Qwen",16,"white",400)
    a,b=[d["study"]["all"][k]["all"] for k in ("old","now")]
    text(16,y+185,("1,500 张 · " if zh else "1,500 images · ")+f"{rate(a):.3%} → {rate(b):.3%}",16,"#76ECD5",700)
    text(16,y+210,"漏报减少，复核量增加。回放不代表模型速度。" if zh else "Fewer misses, more flags. Replay excludes inference.",13)
    text(16,y+234,"漏报指存在字符差异但未提示复核的图片。" if zh else "A miss is a non-exact image without a review flag.",13)
    if mobile:
        text(16,y+270,"双栏的直引号、弯引号对照使用相同的文字。" if zh else "Quote pairs share the same underlying passages.",13)
    return "\n".join(parts+["</svg>",""])


def header(d,zh):
    tag="zh-CN" if zh else "en"
    alt=("英文字符正确率与漏报" if zh else "English character accuracy and missed errors")
    msg=("0.41 对小字更谨慎。双栏正文中的引号只有在首个字形提供依据时才会生成预览。新增提醒会增加人工复核量。"
         if zh else "0.41 flags more small text for review. The quote preview looks for visual evidence in a column’s first glyph. The additional flags increase review work.")
    link=("[方法与局限](benchmarks/prose41.md) · [历次结果](#ocr-效果对比)" if zh else
          "[Methods and limits](benchmarks/prose41.md) · [Earlier results](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/prose41-{tag}-mobile.svg">',
        f'  <img src="benchmarks/prose41-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",msg,"",link,"<!-- ocr-chart:end -->"])


def summary(d,zh):
    lines=["### 0.41 · 小字复核与双栏引号" if zh else "### 0.41 · Small text and quotation marks","",
           ("两引擎分别实测相同的 144 张新图。旧图回放不含模型耗时。漏报和全对仍提示均按图片计数。" if zh else
            "The two live readers processed the same 144 images separately. Replay excludes model time. Review counts refer to images."),"",
           "| 组别 | 版本 | 字符正确率 | 复核 | 全对仍提示 | 漏报 |" if zh else
           "| Set | Version | Accuracy | Flagged | Exact but flagged | Missed |","|---|---|---:|---:|---:|---:|"]
    for group,name in zip(("live","windows","study","follow"),("Tesseract.js","Windows OCR","回放 1,500" if zh else "Replay 1,500","回放 162" if zh else "Replay 162")):
        for k,label in zip(("old","now"),("0.40","0.41")):
            r=d[group]["all"][k]["all"]
            lines.append(f'| {name} | {label} | {rate(r):.3%} | {r["review"]} | {r["unnecessary"]} | {r["miss"]} |')
    return "\n".join(lines+["","[Method / 方法](benchmarks/prose41.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#small-text-and-quotes)",""])
