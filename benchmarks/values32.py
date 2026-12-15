"""Exact numeric-field matches, independent of earlier alphanumeric CER charts."""
from html import escape
from pathlib import Path
import json

COLORS=json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
ENGINES={"glm":"GLM-OCR","tess":"Tesseract.js"}
SCALES=("100","75","50","all")
MODES=("original_exact","base_exact","exact")


def validate(data):
    for e in ENGINES:
        for size in SCALES:
            row=data[e][size]
            if row["count"]!=(819 if size=="all" else 273):
                raise ValueError("Invalid field count")
            for k in MODES:
                if type(row[k]) is not int or not 0<=row[k]<=row["count"]:
                    raise ValueError("Invalid exact match total")
                if size=="all" and row[k]!=sum(data[e][s][k] for s in SCALES[:-1]):
                    raise ValueError("Field totals differ from size groups")
    return data


def rate(row,key):
    return f'{row[key]/row["count"]:.2%}'


def chart(data,zh,mobile):
    width,height=(420,880) if mobile else (960,620)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102237"/>']
    def t(x,y,label,size=14,ink="#D0E1F3",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{ink}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(label))}</text>')
    t(16,32,"0.32 · 数值字段完全匹配率" if zh else "0.32 · Exact numeric field matches",20,"white",700)
    t(16,58,"每档 240 个合成难例和 33 个真实单元格" if zh else "240 synthetic fields + 33 real cells per size",14)
    t(16,81,"符号、大小写和内部空格都要匹配" if zh else "Includes signs, units, case and internal spaces",14)
    t(16,104,"升幅来自公式显示转换 · 不自动采纳候选" if zh else "Gains from notation only · no guesses applied",14,"#FFD485")
    start,span=(8,134) if mobile else (190,250)
    captions=["原图","0.31 放大","0.32 预览"] if zh else ["Native","0.31 padded 2×","0.32 preview"]
    for j,label in enumerate(captions):
        t(start+span*(j+.5),137,label,14,"#73EDD2" if j==2 else "white",700,"middle")
    for i,size in enumerate(SCALES):
        for k,(e,name) in enumerate(ENGINES.items()):
            row=data[e][size]
            top=150+(i*2+k)*(81 if mobile else 48)
            if not k:
                parts.append(f'<path d="M16 {top} H{width-16}" stroke="#3C5269"/>')
            label=("合计" if zh else "All") if size=="all" else size+"%"
            t(16,top+(21 if mobile else 28),label,14,"white",700)
            t(72,top+(21 if mobile else 28),name,14,COLORS[e],700)
            for j,key in enumerate(MODES):
                x,y=start+span*(j+.5),top+(46 if mobile else 21)
                t(x,y,rate(row,key),15,"#73EDD2" if j==2 else "#E8F0F9",700,"middle")
                for pct,color in ((1,"#3B5066"),(row[key]/row["count"],COLORS[e])):
                    parts.append(f'<rect x="{x-span*.41}" y="{y+8}" width="{span*.82*pct:.5f}" height="5" rx="2" fill="{color}"/>')
    t(16,height-48,"满条 100% · 整个字段都正确才计分" if zh else "Full bar = 100% · higher is better",14,"white",700)
    t(16,height-22,"与旧图的英数逐字符正确率不能直接比较" if zh else "Earlier charts used alphanumeric character scores.",13)
    return "\n".join(parts+["</svg>",""])


def header(data,zh):
    tag="zh-CN" if zh else "en"
    alt="字段完全匹配率" if zh else "Exact field matches"
    for e,name in ENGINES.items():
        alt+=" · "+name+" "+" / ".join(rate(data[e]["all"],k) for k in MODES)
    note=("数值模式保留首轮原文。GLM-OCR 多了 124 个完全匹配的字段，全部来自公式符号显示转换。Tesseract.js 自动结果持平。两次重读都可能漏掉同一负号或小数点。"
          if zh else "Value mode preserves the first reading. GLM-OCR gained 124 exact matches from rendering formula notation. Tesseract.js tied its enlarged baseline. Repeated readings can miss the same sign or decimal point.")
    link=("[方法与漏报](benchmarks/values32.md) · [历次对比](#ocr-效果对比)" if zh else
          "[Method and missed errors](benchmarks/values32.md) · [Earlier comparisons](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/values32-{tag}-mobile.svg">',
        f'  <img src="benchmarks/values32-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data,zh):
    lines=["### 0.32 · 数值字段完全匹配率" if zh else "### 0.32 · Exact numeric field matches","",
           "| 引擎 | 尺寸 | 原图 | 0.31 放大 | 0.32 预览 | 完全匹配数 |" if zh else
           "| Engine | Size | Native | 0.31 padded 2× | 0.32 preview | Exact fields |",
           "|---|---|---:|---:|---:|---:|"]
    for e,name in ENGINES.items():
        for size in SCALES:
            row=data[e][size]
            label=("合计" if zh else "All") if size=="all" else size+"%"
            lines.append("| "+" | ".join([name,label]+[rate(row,k) for k in MODES]+[f'{row["exact"]} / {row["count"]}'])+" |")
    lines+=["",("三档共享内容。单独看 99 张 SQLite 单元格截图，GLM-OCR 完全匹配 99 张，Tesseract.js 匹配 97 张。另两张的正确候选未自动采纳。"
               if zh else "The three sizes repeat content. Among 99 SQLite cell crops, GLM-OCR matched 99 and Tesseract.js matched 97. The two correct alternatives remained pending."),"",
            "[Method / 方法](benchmarks/values32.md) · [Python / Skill](skills/ocr-context-corrector/references/values.md)"]
    return "\n".join(lines)
