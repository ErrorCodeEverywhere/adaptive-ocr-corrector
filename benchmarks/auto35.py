"""Compare adaptive and fixed-engine routing on the same unlabeled image stream."""
from html import escape
from pathlib import Path
import runpy
from statistics import median

legacy=runpy.run_path(str(Path(__file__).with_name("six34.py")))
ENGINES=legacy["ENGINES"]
COLORS=legacy["PALETTE"]
SIZES=legacy["SIZES"]
TASKS=("prose","table","value")
NAMES={"glm":"glm-ocr","tess":"tesseract-js","vl":"paddleocr-vl",
       "paddle":"paddle","windows":"windows","qwen":"qwen3-vl"}


def validate(data):
    for profile in ("auto","dual",*NAMES.values()):
        for task,units,n in zip(TASKS,(400,119,273),(94848,8350,273)):
            rows=data["scores"][profile][task]
            for size in SIZES:
                row=rows[size];copies=3 if size=="all" else 1
                if row["images"]!=units*copies or row["n"]!=n*copies:
                    raise ValueError("Unexpected sample size")
                for k in ("errors","calls","review","glm","qwen"):
                    if type(row[k]) is not int or row[k]<0:
                        raise ValueError("Invalid count")
                    if size=="all" and row[k]!=sum(rows[s][k] for s in SIZES[:-1]):
                        raise ValueError("Inconsistent count")
                if row["review"]>row["images"] or row["calls"]<row["images"]:
                    raise ValueError("Invalid review totals")
                if task=="value" and row["errors"]>row["n"]:
                    raise ValueError("Invalid exact match count")
    for values in data["seconds"].values():
        if len(values)!=3 or min(values)<=0:
            raise ValueError("Expected three warm runs")
    return data


def rate(data,profile,task,size="all"):
    r=data["scores"][profile][task][size]
    return max(0,1-r["errors"]/r["n"])


def labels(zh):
    return [("英文正文 · 逐字符","400 段 × 3"),("英文表格 · 逐字符","119 行 × 3"),
            ("数值与符号 · 整个字段","273 个字段 × 3")] if zh else [
            ("English prose · characters","400 passages × 3"),("English tables · characters","119 rows × 3"),
            ("Numbers & symbols · exact fields","273 fields × 3")]


def chart(data,matched,zh,mobile):
    width=420 if mobile else 960
    step=53 if mobile else 37
    head=110 if mobile else 86
    block=head+step*6+6
    height=78+(block+9)*3+94
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Arial, Microsoft YaHei, sans-serif">',
         '<rect width="100%" height="100%" fill="#0A182A" rx="16"/>']
    def t(x,y,s,font=14,ink="#D1E3F4",weight=400,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{ink}" font-size="{font}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')
    t(16,30,"0.35 · 自动选引擎" if zh else "0.35 · Adaptive reading",21,"white",700)
    t(16,55,"100%、75%、50% 三档合计 · 满条 100%" if zh else "Pooled 100%, 75% and 50% sizes · full bar = 100%",13)
    for i,(title,sample) in enumerate(labels(zh)):
        top=74+i*(block+9)
        task=TASKS[i];accent=("#81EDD2","#8AD4FF","#FFDB99")[i]
        out.append(f'<rect x="8" y="{top}" width="{width-16}" height="{block}" rx="12" fill="#132A42"/>')
        t(20,top+24,title,16 if mobile else 19,"white",700)
        t(20,top+46,sample,13)
        t(width-20,top+25,legacy["pct"](i,rate(data,"auto",task)),18 if mobile else 23,accent,700,"end")
        t(width-20,top+46,"自动选择正确率" if zh else "Adaptive score",13,accent,400,"end")
        start,span=(11,99) if mobile else (198,187)
        if mobile:
            t(20,top+72,"下方每行固定使用一种引擎" if zh else "Fixed engine in each row",13)
        else:
            t(20,top+head-10,"固定引擎" if zh else "Fixed engine",13)
        headings=["原图","只放大 2×","放大加边","单引擎处理"] if zh else ["Native","2× only","Padded 2×","Fixed + review"]
        for j,s in enumerate(headings):
            t(start+span*(j+.5),top+head-10,s,12 if mobile else 14,"#D6E8F8",700,"middle")
        for k,(e,name) in enumerate(ENGINES.items()):
            y=top+head+k*step
            t(21,y+(12 if mobile else 21),name,14,COLORS[e],700)
            scores=matched["all"][i][e][:3]+[rate(data,NAMES[e],task)]
            for j,v in enumerate(scores):
                x=start+span*(j+.5);base=y+(31 if mobile else 15)
                t(x,base,legacy["pct"](i,v),14 if mobile else 15,accent if j==3 else "white",700,"middle")
                for f,c in ((1,"#425B74"),(v,COLORS[e])):
                    out.append(f'<rect x="{x-span*.41}" y="{base+6}" width="{span*.82*f:.6f}" height="5" rx="2" fill="{c}"/>')
    t(16,height-68,"历史读数回放 · 正文和表格只计英数字符" if zh else "Replayed OCR · prose and tables count letters and digits.",13)
    t(16,height-44,"数值每档含 240 个人工难例，保留符号和内部空格。" if zh else "Exact fields include 240 synthetic cases per size.",13,"#FFDB99")
    t(16,height-20,"Windows 对高度 11–38 像素的数值原图全部空读。" if zh else "Windows returned no text on native 11–38 px fields.",13)
    return "\n".join(out+["</svg>",""])


def header(data,zh):
    tag="zh-CN" if zh else "en"
    alt=" / ".join(labels(zh)[i][0]+" "+legacy["pct"](i,rate(data,"auto",t)) for i,t in enumerate(TASKS))
    note=("在同一批截图上，自动模式的三组总分都与该组最高的固定引擎持平。实际选择了 GLM-OCR 和 Qwen。表格只在识别出列结构时才进入局部复核。"
          if zh else "Adaptive routing matched the highest fixed-engine score on each of these three sets. It selected GLM-OCR and Qwen. Local table review depends on detecting column structure.")
    link=("[各档与速度](#ocr-效果对比) · [路由方法与局限](benchmarks/auto35.md)" if zh else
          "[Scores by size and timing](#ocr-comparison) · [Method and limits](benchmarks/auto35.md)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/auto35-{tag}-mobile.svg">',
        f'  <img src="benchmarks/auto35-{tag}.svg" width="100%" alt="{escape(alt)}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data,zh):
    lines=["### 0.35 · 自动选择与固定引擎" if zh else "### 0.35 · Adaptive vs fixed engines","",
           ("同一个路由器分别配置六个、两个或单个引擎。每张图只传入像素，所有配置使用相同的处理规则。正文和表格按英数字符计分，数值组要求整个字段完全匹配。"
            if zh else "We gave the same router six readers, two readers or one fixed reader. It received pixels only. Prose and tables count alphanumeric characters. Numeric fields require an exact match."),"",
           "| 配置 | 正文 | 表格 | 数值 | 36 张图耗时 |" if zh else "| Configuration | Prose | Tables | Numeric | 36 crops |",
           "|---|---:|---:|---:|---:|"]
    for key,title in [("auto","六款可选" if zh else "All six available"),("dual","GLM + Qwen")]+[(NAMES[e],n) for e,n in ENGINES.items()]:
        tm=f'{median(data["seconds"][key]):.2f} s' if key in data["seconds"] else "—"
        lines.append("| "+" | ".join([title]+[legacy["pct"](i,rate(data,key,t)) for i,t in enumerate(TASKS)]+[tm])+" |")
    lines+=["",("计时仅覆盖三种配置。每组 12 张，取三轮批次的中位数，不计模型启动。六款可选与 GLM + Qwen 的回放结果相同。"
                 if zh else "Three configurations were timed live with 12 crops per task. Times are median batch seconds over three warm runs. All-six and GLM + Qwen produced identical previews in replay."),"",
            "<details><summary>"+("0.35 各档正确率" if zh else "0.35 scores by size")+"</summary>","",
            "| 尺寸 | 配置 | 正文 | 表格 | 数值 |" if zh else "| Size | Configuration | Prose | Tables | Numeric |",
            "|---|---|---:|---:|---:|"]
    for s in SIZES[:-1]:
        for key,title in [("auto","自动" if zh else "Adaptive")]+[(NAMES[e],n) for e,n in ENGINES.items()]:
            lines.append("| "+" | ".join([s+"%",title]+[legacy["pct"](i,rate(data,key,t,s)) for i,t in enumerate(TASKS)])+" |")
    lines+=["","</details>","","[Method / 方法](benchmarks/auto35.md) · [Python / CLI](skills/ocr-context-corrector/references/adaptive.md)",""]
    return "\n".join(lines)
