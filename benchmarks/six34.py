"""Six local readers. Separate character scores and exact field matches."""
from html import escape
from pathlib import Path
import json

PALETTE = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
ENGINES = {"glm":"GLM-OCR", "tess":"Tesseract.js", "vl":"PaddleOCR-VL-1.8",
           "paddle":"PP-OCRv5", "windows":"Windows OCR", "qwen":"Qwen3-VL-2B"}
SIZES = ("100","75","50","all")
STAGES = ("native","zoom","padded","current")


def aggregate(prose, data):
    """Validate paired denominators before rendering either language."""
    scores = {}
    for size in SIZES:
        selected = [r for scale, group in prose['scales'].items() if size in ('all',scale)
                    for r in group.values() if r['family'] in ('rust','sqlite','astro')]
        n = sum(r['n'] for r in selected)
        copies = 3 if size=='all' else 1
        if len(selected)!=400*copies or n!=94848*copies:
            raise ValueError("Unexpected prose denominator")
        scores[size]=[{}, {}, {}]
        for e in ENGINES:
            name="pp" if e=="paddle" else e
            fields=[prose['fields'].index(name+'_'+s) for s in ('native','zoom','border','auto')]
            scores[size][0][e]=[max(0,1-sum(r['edits'][i] for r in selected)/n) for i in fields]
            for i,(task,units,den) in enumerate([("table",119,8350),("value",273,273)],1):
                rows=data[task][e]
                row=rows[size]
                if row["n"]!=den*copies or row["images"]!=units*copies:
                    raise ValueError("Mismatched six-reader sample")
                for key in (*STAGES,"better","worse","empty","calls","stopped"):
                    val=row[key]
                    if type(val) is not int or val<0:
                        raise ValueError("Invalid count")
                    if size=="all" and val!=sum(rows[s][key] for s in SIZES[:-1]):
                        raise ValueError("Nonadditive totals")
                    if ((task=="value" and key in STAGES) or key in ("empty","better","worse")) and val>row["images"]:
                        raise ValueError("Field count exceeds number of images")
                if row["better"]+row["worse"]>row["images"]:
                    raise ValueError("Invalid paired counts")
                if task=="value" and row["padded"]-row["current"]!=row["better"]-row["worse"]:
                    raise ValueError("Field gain and loss counts disagree")
                scores[size][i][e]=[max(0,1-row[k]/row['n']) for k in STAGES]
    return scores


def labels(zh):
    return [
        ("英文正文 · 英数逐字符正确率","0.24 · 400 段 · 1,200 张", "自动处理"),
        ("英文表格 · 英数逐字符正确率","0.34 · 119 行 · 357 张", "按需重读"),
        ("数值与符号 · 整个字段完全匹配率","0.34 · 273 个字段 · 819 张", "数值复核"),
    ] if zh else [
        ("English prose · alphanumeric accuracy","0.24 · 400 passages · 1,200 crops","Auto"),
        ("English tables · alphanumeric accuracy","0.34 · 119 rows · 357 crops","Smart retries"),
        ("Numbers & symbols · exact field match","0.34 · 273 fields · 819 crops","Preview"),
    ]


def pct(i,v):
    return f"{v:.3%}" if i<2 else f"{v:.2%}"


def chart(rows,zh,mobile):
    w = 420 if mobile else 960
    gap = 56 if mobile else 38
    offset = 81 if mobile else 62
    block = offset+gap*len(ENGINES)+5
    h = 69+3*(block+9)+83
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Arial, Microsoft YaHei, sans-serif">',
             '<rect width="100%" height="100%" rx="16" fill="#0B192B"/>']
    def t(x,y,s,size=14,col="#C7DAED",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{col}" text-anchor="{anchor}">{escape(s)}</text>')
    t(16,30,"六款 OCR · 分场景正确率" if zh else "Six OCR engines by task",21,"#F6FAFF",700)
    t(16,53,"合计 100%、75%、50% 三档 · 满条为 100%" if zh else
      "Pooled 100%, 75% and 50% sizes · full bar = 100%",13)
    top=69
    for i,(title,caption,last) in enumerate(labels(zh)):
        start,step=(11,99.5) if mobile else (198,187)
        accent=("#77E7CA","#84CFFF","#FFD38C")[i]
        parts.append(f'<rect x="8" y="{top}" width="{w-16}" height="{block}" rx="11" fill="#142940"/>')
        t(21,top+25,title,16 if mobile else 18,accent,700)
        t(21 if mobile else w-22,top+(46 if mobile else 25),caption,13,"#C1D3E6",400,"start" if mobile else "end")
        columns=["原图","仅放大 2 倍","放大加边",last] if zh else ["Native","2× only","Padded 2×",last]
        for j,key in enumerate(columns):
            t(start+step*(j+.5),top+offset-10,key,13,accent if j==3 else "#D3E3F0",700,"middle")
        for k,(engine,values) in enumerate(rows["all"][i].items()):
            y=top+offset+k*gap
            t(21,y+(12 if mobile else 20),ENGINES[engine],14,PALETTE[engine],700)
            for j,v in enumerate(values):
                x=start+step*(j+.5)
                base=y+(32 if mobile else 15)
                t(x,base,pct(i,v),14 if mobile else 15,"#FFFFFF" if j<3 else accent,700,"middle")
                for f,c in ((1,"#405976"),(v,PALETTE[engine])):
                    parts.append(f'<rect x="{x-step*.41}" y="{base+7}" width="{step*.82*f:.5f}" height="5" rx="2" fill="{c}"/>')
        top+=block+9
    t(16,top+14,"数值组每档有 240 个人工难例和 33 个真实单元格。" if zh else
      "Numeric set · 240 synthetic and 33 real fields per size.",13,"#FFD38C")
    t(16,top+37,"数值组保留符号、大小写和内部空格。请在同组内比较。" if zh else
      "Exact match includes signs, case and internal spaces.",13)
    t(16,top+60,"Windows 在高度 11–38 像素的数值原图上全部空读。" if zh else
      "Windows returned no text on native 11–38 px field crops.",13)
    return "\n".join(parts+["</svg>",""])


def header(rows,zh):
    tag="zh-CN" if zh else "en"
    alts=[]
    for i,(title,_,_) in enumerate(labels(zh)):
        alts.append(title+" · "+", ".join(ENGINES[k]+" "+pct(i,v[-1]) for k,v in rows["all"][i].items()))
    intro=("前两组按英数字符计分。数值组要求整个字段完全匹配。Windows OCR 在数值原图上全部空读，只加白边后有 644 张返回了文字，其中 236 张完全匹配。"
           if zh else "Prose and tables score letters and digits. Numeric fields must match in full. Windows OCR returned empty readings on every native numeric crop. Adding only a white border produced 644 nonempty readings and 236 exact matches.")
    link=("[按尺寸查看](#ocr-效果对比) · [评估方法](benchmarks/six34.md)" if zh else
          "[Results by size](#ocr-comparison) · [Study design](benchmarks/six34.md)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/six34-{tag}-mobile.svg">',
        f'  <img src="benchmarks/six34-{tag}.svg" width="100%" alt="{escape(" / ".join(alts))}">',
        "</picture>","",intro,"",link,"<!-- ocr-chart:end -->"])


def summary(rows,zh):
    lines=["### 0.34 · 六款引擎对照" if zh else "### 0.34 · Six engines on matched crops","",
           ("原图指对应尺寸的输入。仅放大用双三次插值将宽高翻倍。加边列还在四周各加 32 像素白边。表格和数值的最后一列均从加边读数开始，调用同一引擎。数值候选未经确认，不计入成绩。"
            if zh else "Native reads the crop at the indicated size. Bicubic 2× doubles each dimension. Padding adds 32 white pixels per edge. For tables and values, the last column starts with padded 2× and uses the same engine. Pending alternatives earn no credit."),"",
           ("英文正文是 0.24 历史对照，排除了 100 组界面文案。每档有 94,848 个英数字符。自动处理可选择原图，Windows 和 Tesseract.js 还可调用 Paddle 行模型。表格每档 8,350 个英数字符。数值组每档 273 个字段，要求大小写、符号和内部空格也匹配。"
            if zh else "Prose reuses 0.24 after excluding 100 UI samples. Each size has 94,848 letters and digits. Auto may use the native frame. Windows and Tesseract.js Auto may call a Paddle line reader. Tables have 8,350 alphanumeric characters per size. Numeric results require exact case, symbols and internal spaces across 273 fields per size."),""]
    for i,(title,cap,last) in enumerate(labels(zh)):
        lines += ["<details>",f"<summary>{title} · {cap}</summary>","",
                  ("| 尺寸 | 引擎 | 原图 | 仅放大 2 倍 | 放大加边 | " if zh else "| Size | Engine | Native | 2× only | Padded 2× | ")+last+" |",
                  "|---|---|---:|---:|---:|---:|"]
        for size in SIZES:
            label=("合计" if zh else "All") if size=="all" else size+"%"
            for e,values in rows[size][i].items():
                lines.append("| "+" | ".join([label,ENGINES[e]]+[pct(i,v) for v in values])+" |")
        lines+=["","</details>",""]
    return "\n".join(lines)
