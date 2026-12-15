"""Three separate reading tasks. Keep original cohorts, units and historical versions visible."""
from html import escape
from pathlib import Path
import json

PALETTE = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
ENGINES = {"glm":"GLM-OCR", "tess":"Tesseract.js", "vl":"PaddleOCR-VL-1.8",
           "paddle":"PP-OCRv5", "windows":"Windows OCR", "qwen":"Qwen3-VL-2B"}
SIZES = ("100", "75", "50", "all")


def aggregate(prose, tables, values):
    rows = {}
    for size in SIZES:
        selected = [r for scale, group in prose["scales"].items() if size in ("all",scale)
                    for r in group.values() if r["family"] in ("rust","sqlite","astro")]
        n = sum(r["n"] for r in selected)
        copies = 3 if size == "all" else 1
        if len(selected) != 400*copies or n != 94848*copies:
            raise ValueError("English prose sample changed")
        readings = {}
        for e in ENGINES:
            name = "pp" if e=="paddle" else e
            columns = [prose["fields"].index(name+"_"+k) for k in ("native","border","auto")]
            readings[e] = [max(0, 1-sum(r["edits"][i] for r in selected)/n) for i in columns]
        rows[size] = [readings,
            {e:[1-tables[e][size][k]/tables[e][size]["n"] for k in ("native","base","smart")]
             for e in ("glm","tess")},
            {e:[values[e][size][k]/values[e][size]["count"] for k in ("original_exact","base_exact","exact")]
             for e in ("glm","tess")}]
    return rows


def labels(zh):
    return [
        ("英文正文 · 英数逐字符正确率","0.24 · 400 段 · 1,200 张", "自动处理"),
        ("英文表格 · 英数逐字符正确率","0.31 · 119 行 · 357 张", "按需重读"),
        ("数值与符号 · 整个字段完全匹配率","0.32 · 273 个字段 · 819 张", "符号预览"),
    ] if zh else [
        ("English prose · alphanumeric accuracy","0.24 · 400 passages · 1,200 crops","Auto"),
        ("English tables · alphanumeric accuracy","0.31 · 119 rows · 357 crops","Smart retries"),
        ("Numbers & symbols · exact field match","0.32 · 273 fields · 819 crops","Preview"),
    ]


def pct(i,v):
    return f"{v:.3%}" if i<2 else f"{v:.2%}"


def chart(rows,zh,mobile):
    w = 420 if mobile else 960
    h = 1076 if mobile else 782
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Arial, Microsoft YaHei, sans-serif">',
             '<rect width="100%" height="100%" rx="16" fill="#0B192B"/>']
    def t(x,y,s,size=14,col="#C7DAED",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{col}" text-anchor="{anchor}">{escape(s)}</text>')
    t(16,29,"OCR 正确率对照" if zh else "OCR accuracy by task",21,"#F6FAFF",700)
    t(16,53,"合计 100%、75%、50% 三档 · 满条为 100%" if zh else
      "Pooled 100%, 75% and 50% sizes · full bar = 100%",13)
    top = 69
    for i,(title,caption,last) in enumerate(labels(zh)):
        start,step=(11,132) if mobile else (218,239)
        gap = 61 if mobile else 41
        offset = 85 if mobile else 62
        height = offset+gap*len(rows["all"][i])+8
        accent = ("#77E7CA","#84CFFF","#FFD38C")[i]
        parts.append(f'<rect x="8" y="{top}" width="{w-16}" height="{height}" rx="11" fill="#142940"/>')
        t(21,top+25,title,16 if mobile else 18,accent,700)
        t(21 if mobile else w-22,top+(47 if mobile else 25),caption,13,"#C1D3E6",400,"start" if mobile else "end")
        columns=["原图","放大加边",last] if zh else ["Native","Padded 2×",last]
        for j,key in enumerate(columns):
            t(start+step*(j+.5),top+offset-10,key,13,"#D3E3F0",700,"middle")
        for k,(engine,values) in enumerate(rows["all"][i].items()):
            y=top+offset+k*gap
            t(21,y+(12 if mobile else 21),ENGINES[engine],14,PALETTE[engine],700)
            for j,v in enumerate(values):
                x=start+step*(j+.5)
                base=y+(34 if mobile else 15)
                t(x,base,pct(i,v),15,"#FFFFFF" if j<2 else accent,700,"middle")
                for f,c in ((1,"#405976"),(v,PALETTE[engine])):
                    parts.append(f'<rect x="{x-step*.42}" y="{base+7}" width="{step*.84*f:.5f}" height="5" rx="2" fill="{c}"/>')
        top+=height+9
    t(16,top+13,"数值组每档含 240 个人工难例、33 个真实单元格。" if zh else
      "Numeric set · 240 synthetic and 33 real fields per size.",13,"#FFD38C")
    t(16,top+34,"数值组保留符号、大小写和内部空格，不能跨组比较。" if zh else
      "Exact match includes signs, case and spaces. Compare within a task.",12 if mobile else 13)
    return "\n".join(parts+["</svg>",""])


def header(rows,zh):
    tag="zh-CN" if zh else "en"
    alts=[]
    for i,(title,_,_) in enumerate(labels(zh)):
        alts.append(title+" · "+", ".join(ENGINES[k]+" "+pct(i,v[-1]) for k,v in rows["all"][i].items()))
    intro=("前两组按英数字符计分，第三组要求整个数值字段完全匹配。三个版本使用不同样本。英文自动模式中的 Windows OCR 和 Tesseract.js 可调用 Paddle 行识别。"
           if zh else "Prose and tables score letters and digits. Numeric fields must match in full. Each study used a different sample. Windows OCR and Tesseract.js Auto can use a Paddle line reader.")
    link=("[按尺寸查看](#ocr-效果对比) · [双引擎数值核对](benchmarks/cross33.md)" if zh else
          "[Breakdown by size](#ocr-comparison) · [Two-engine field checks](benchmarks/cross33.md)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/overview33-{tag}-mobile.svg">',
        f'  <img src="benchmarks/overview33-{tag}.svg" width="100%" alt="{escape(" / ".join(alts))}">',
        "</picture>","",intro,"",link,"<!-- ocr-chart:end -->"])


def summary(rows,zh):
    lines=["### 三组测试的计分方式" if zh else "### How to read the three studies","",
           ("前两组忽略大小写和标点。数值组仅去掉首尾空白，保留大小写、符号和内部空格。原图列直接识别对应尺寸。放大列将该图放大两倍并在四周各加 32 像素白边。各组最后一列采用对应版本的处理方式。"
            if zh else "Prose and tables ignore case and punctuation. Numeric fields retain case, signs and internal spaces. Native reads each crop as supplied. Padded 2× doubles each dimension and adds a 32 px white border. The final column uses the indicated version’s processing policy."),"",
           ("英文正文从 0.24 原始计数重算，包含 Rust、SQLite 和天文学正文，排除 100 组界面文案。每档 94,848 个英数字符。自动处理可能选择原图或重读，个别引擎的结果会退步。"
            if zh else "The 0.24 prose subset uses Rust, SQLite and astronomy passages, excluding 100 UI samples. Each size has 94,848 letters and digits. Auto can select the original frame or retry lines. Some engines regress."),""]
    for i,(title,cap,last) in enumerate(labels(zh)):
        lines += ["<details>",f"<summary>{title} · {cap}</summary>","",
                  ("| 尺寸 | 引擎 | 原图 | 放大加边 | " if zh else "| Size | Engine | Native | Padded 2× | ")+last+" |",
                  "|---|---|---:|---:|---:|"]
        for size in SIZES:
            label=("合计" if zh else "All") if size=="all" else size+"%"
            for e,values in rows[size][i].items():
                lines.append("| "+" | ".join([label,ENGINES[e]]+[pct(i,v) for v in values])+" |")
        lines+=["","</details>",""]
    return "\n".join(lines)
