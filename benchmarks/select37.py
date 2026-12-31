"""Adaptive page policy, with old controls and held-out results kept separate."""
from pathlib import Path
import json
from html import escape

COLORS=json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
ENGINES={"glm":"GLM-OCR","tess":"Tesseract.js","vl":"PaddleOCR-VL-1.8",
         "paddle":"PP-OCRv5","windows":"Windows OCR","qwen":"Qwen3-VL-2B"}
MODES=("whole","mixed","smart")
SIZES=("100","75","50","all")
GROUPS={"hold":16,"new":27,"old":33}


def validate(data):
    for batch,count in GROUPS.items():
        for e in (["adaptive",*ENGINES] if batch=="old" else ["adaptive"]):
            rows=data[batch][e]
            for size in SIZES:
                r=rows[size]
                if r["images"]!=count*(3 if size=="all" else 1) or r["n"]<1:
                    raise ValueError("Unexpected sample size")
                if r["split"]>r["images"] or r["better"]+r["worse"]>r["images"]:
                    raise ValueError("Invalid paired counts")
                for name in ("n","strict_n","split","better","worse",*MODES):
                    if type(r[name]) is not int or r[name]<0:
                        raise ValueError("Invalid distance or count")
                    if size=="all" and r[name]!=sum(rows[s][name] for s in SIZES[:-1]):
                        raise ValueError("Inconsistent totals")
        if any(data["timings"][batch][m]<=0 for m in MODES):
            raise ValueError("Invalid time")
    return data


def rate(row,k):
    return max(0,1-row[k]/row["n"])


def group_labels(zh):
    return ({"hold":"留出组","new":"调整组","old":"回归组"} if zh else
            {"hold":"Held out","new":"Tuning","old":"Regression"})


def chart(data,zh,mobile):
    width,height=(420,942) if mobile else (960,708)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102237"/>']
    def t(x,y,value,size=14,col="#CCDEEF",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{col}" text-anchor="{anchor}">{escape(str(value))}</text>')
    def rule(y):
        parts.append(f'<path d="M16 {y} H{width-16}" stroke="#39526A"/>')
    t(16,32,"0.37 · 按需页面分区" if zh else "0.37 · Selective page splitting",21,"white",700)
    t(16,57,"英数逐字符正确率 · 原尺寸、75%、50% 合计" if zh else "Alphanumeric accuracy · 100%, 75% and 50% pooled",14)
    t(16,80,"自动选择 · GLM-OCR + Qwen" if zh else "Adaptive · GLM-OCR + Qwen",14)
    rule(94)
    start,step=(10,133) if mobile else (215,239)
    def headings(y):
        for j,s in enumerate(["0.35 整页","0.36 分区","0.37 按需"] if zh else ["0.35 whole","0.36 split","0.37 smart"]):
            t(start+step*(j+.5),y,s,14,"#83F1D5" if j==2 else "#D3E4F8",700,"middle")
    headings(120)
    def chartrow(top,name,ink,r):
        t(17,top+(15 if mobile else 21),name,14,ink,700)
        for j,k in enumerate(MODES):
            v=rate(r,k);x=start+step*(j+.5);y=top+(38 if mobile else 17)
            t(x,y,f"{v:.3%}",15,"#75F0CE" if j==2 else "white",700,"middle")
            for f,c in ((1,"#405976"),(v,ink)):
                parts.append(f'<rect x="{x-step*.42}" y="{y+7}" width="{step*.84*f:.5f}" height="5" rx="2" fill="{c}"/>')
    gap=63 if mobile else 40
    for i,(batch,label) in enumerate(group_labels(zh).items()):
        r=data[batch]["adaptive"]["all"]
        chartrow(133+i*gap,label+" · "+str(r["images"])+(" 张" if zh else " images"),"#93CFF8",r)
    top=133+3*gap
    rule(top)
    t(17,top+27,"固定引擎 · 原回归组 99 张" if zh else "Fixed readers · 99 regression images",16,"white",700)
    headings(top+54)
    for i,(key,name) in enumerate(ENGINES.items()):
        chartrow(top+65+i*gap,name,COLORS[key],data["old"][key]["all"])
    rule(height-117)
    a=data["timings"]["hold"]
    t(17,height-91,"留出组 · 48 张图的自动模式总用时" if zh else "Held out · adaptive time for 48 images",15,"white",700)
    t(17,height-65,"  →  ".join(f"{a[k]:.2f} s" for k in MODES),16,"#FFD58C",700)
    t(17,height-40,"满条 100% · 忽略空格、符号和大小写" if zh else "Full bar = 100% · ignores case and punctuation",13)
    t(17,height-18,"同一页的三种尺寸共享内容。" if zh else "The same pages appear at three sizes.",13)
    return "\n".join(parts+["</svg>",""])


def header(data,zh):
    tag="zh-CN" if zh else "en"
    r=data["hold"]["adaptive"]["all"]
    alt=("留出组整页、分区、按需处理" if zh else "Held-out whole, split and selective readings")+" · "+" / ".join(f"{rate(r,k):.3%}" for k in MODES)
    note=("按需模式优先分开明显的左右栏。其他页面通常先读整图。需要逐区明细时可保留完整分区。结果随引擎和版式变化。"
          if zh else "Smart mode looks for parallel columns and usually reads other pages as one image. Use full segmentation for region details. Results vary by engine and layout.")
    link=("[方法与限制](benchmarks/select37.md) · [各档结果](#ocr-效果对比)" if zh else
          "[Methods and limits](benchmarks/select37.md) · [Results by size](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/select37-{tag}-mobile.svg">',
        f'  <img src="benchmarks/select37-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data,zh):
    lines=["### 0.37 · 按需页面分区" if zh else "### 0.37 · Selective page splitting","",
           ("同一对本地模型按三种方式处理同一张图。计时轮换执行顺序，每张图每种配置运行一次。不同组的内容与分母不同。"
            if zh else "Two local models were available to each policy. Execution order rotated across images, with one warm run per policy and image. Each cohort has its own denominator."),"",
           "| 组别 | 图片 | 整页 | 完整分区 | 按需 | 完整 → 按需耗时 |" if zh else
           "| Set | Images | Whole | Split | Smart | Split → smart time |","|---|---:|---:|---:|---:|---:|"]
    for batch,label in group_labels(zh).items():
        r=data[batch]["adaptive"]["all"];a=data["timings"][batch]
        lines.append("| "+" | ".join([label,str(r["images"])]+[f"{rate(r,k):.3%}" for k in MODES]+[f'{a["mixed"]:.2f} s → {a["smart"]:.2f} s'])+" |")
    lines+=["","<details><summary>"+("按尺寸比较" if zh else "Compare sizes")+"</summary>","",
            "| 组别 | 尺寸 | 整页 | 完整分区 | 按需 | 按需切分图数 |" if zh else
            "| Set | Size | Whole | Split | Smart | Images split by smart mode |","|---|---:|---:|---:|---:|---:|"]
    for batch,label in group_labels(zh).items():
        for size in SIZES[:-1]:
            r=data[batch]["adaptive"][size]
            lines.append("| "+" | ".join([label,size+"%"]+[f"{rate(r,k):.3%}" for k in MODES]+[str(r["split"])])+" |")
    lines+=["","</details>","","[Method / 方法](benchmarks/select37.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting)",""]
    return "\n".join(lines)
