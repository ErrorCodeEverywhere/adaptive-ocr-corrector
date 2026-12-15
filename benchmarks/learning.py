"""Rebuild the bilingual learning comparison from aggregate distances only."""
from html import escape
from pathlib import Path
import json

BASE = Path(__file__).parent
COLORS = json.loads((BASE/"chart-colors.json").read_text("utf8"))
MODELS = {"glm":"GLM-OCR", "tess":"Tesseract.js"}
SETS = {"natural":105573, "cards":73977, "check":24711}


def validate(data):
    if data["version"] != "0.25.0a1":
        raise ValueError("Unknown learning study")
    for sample,n in SETS.items():
        for engine in MODELS:
            row=data[sample][engine]
            steps = ([0,500] if sample=="check" else
                     [0,10,50,61] if (sample,engine)==("natural","glm") else [0,10,50,100,500])
            if row["steps"]!=steps or row["n"]!=n:
                raise ValueError("Changed feedback budget or test denominator")
            for key in ("E","G"):
                if len(row[key])!=len(steps):
                    raise ValueError("Missing checkpoint")
            for x in [row["A"],row["B"],*row["E"],*row["G"]]:
                if type(x) is not int or x<0:
                    raise ValueError("Invalid edit count")
            if sample!="check" and row["E"][0]!=row["C"]:
                raise ValueError("The zero-feedback control must equal the static glossary")
    return data


def accuracy(r,k,i=-1):
    e=r[k][i] if isinstance(r[k],list) else r[k]
    return max(0,1-e/r["n"])


def chart(data,zh,mobile):
    def tr(en,cn):return cn if zh else en
    w,h=(528,842) if mobile else (1000,752)
    pad=16 if mobile else 30
    fg,muted,teal,gold="#f8fafc","#c4d6ee","#62edce","#ffce89"
    title=tr("OCR feedback · English","英文 OCR · 反馈学习")
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
         f'<title id="title">{title}</title><desc id="desc">{escape(description(data,zh))}</desc>',
         '<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#142d46"/><stop offset="1" stop-color="#0d182b"/></linearGradient></defs>',
         f'<rect width="{w}" height="{h}" rx="18" fill="url(#bg)"/>',
         '<g font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" style="font-variant-numeric:tabular-nums">']
    def text(x,y,t,size=16,color=fg,bold=400,anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{bold}" text-anchor="{anchor}">{escape(t)}</text>')
    def rule(y):
        svg.append(f'<path d="M{pad} {y}H{w-pad}" stroke="#37516b"/>')
    text(pad,36,title,24 if mobile else 27,fg,700)
    text(w-pad,35,"0.25.0a1 "+tr("preview","预览版"),16,gold,600,"end")
    text(pad,64,tr("Alphanumeric accuracy · higher is better", "英数综合正确率（越高越好）"),18,gold,600)
    heads=tr(("Input","Legacy","Guarded"),("输入基线","原学习策略","保守策略"))
    colors=(muted,"#c5b0ff",teal)
    start=151 if mobile else 260
    span=(w-pad-start)/3
    for i,head in enumerate(heads):
        text(start+(i+.5)*span,101,head,16 if mobile else 18,colors[i],700,"middle")
    captions=tr(("Held-out prose · 180 passages","Project names · 96 synthetic panels","Similar names · 32 new synthetic panels"),
                ("普通文档 · 180 段留出文字","项目名称 · 96 张合成面板","相似名称 · 新增 32 张合成面板"))
    for j,sample in enumerate(SETS):
        y=116+j*124
        rule(y)
        text(pad,y+25,captions[j],17 if mobile else 19,fg,600)
        for row,(k,model) in enumerate(MODELS.items()):
            r=data[sample][k]
            line=y+54+row*38
            text(pad,line+4,model,17,COLORS[k],700)
            for i,key in enumerate(["B","E","G"]):
                a=accuracy(r,key)
                x=start+i*span+5
                text(x+span/2-5,line,f"{a:.3%}",16 if mobile else 18,colors[i],700,"middle")
                svg.append(f'<rect x="{x}" y="{line+6}" width="{span-10}" height="6" rx="2" fill="#374d66"/>')
                svg.append(f'<rect id="{sample}-{k}-{key}" x="{x}" y="{line+6}" width="{(span-10)*a:.6f}" height="6" rx="2" fill="{colors[i]}"/>')
    rule(488)
    text(pad,515,tr("Project names · guarded accuracy by feedback count","项目名称 · 保守策略随反馈次数的变化"),17 if mobile else 19,fg,700)
    offset=141 if mobile else 208
    step=(w-pad-offset)/5
    for i,n in enumerate(data["cards"]["glm"]["steps"]):
        text(offset+step*(i+.5),548,str(n),16,gold,700,"middle")
    for j,(k,name) in enumerate(MODELS.items()):
        line=579+j*29
        text(pad,line,name,16,COLORS[k],700)
        for i in range(5):
            text(offset+step*(i+.5),line,f'{accuracy(data["cards"][k],"G",i):.2%}',15 if mobile else 18,fg,600,"middle")
    rule(629)
    if mobile:
        notes=tr(["Same content at 100%, 75% and 50%. Full bar = 100%.",
                  "Input = 2× enlargement with a 32 px white border.",
                  "Both reviews use a glossary and simulated labels.",
                  "500 labels per engine, except GLM prose (61).",
                  "Scores isolate project edits before document review.",
                  "The last panel tests the guard on new near-neighbors.",
                  "Case, punctuation and spaces are ignored."],
                 ["同一内容渲染三档尺寸。长条满格为 100%。",
                  "输入基线为放大两倍并在每边加 32 像素白边。",
                  "两种策略均使用词库和模拟反馈。",
                  "每款引擎 500 条反馈，普通文档 GLM 仅 61 条。",
                  "仅计项目层校对，不含后续通用文档复核。",
                  "第三组用新面板检查相似名称的误改。",
                  "忽略大小写、标点与空格。"])
    else:
        notes=tr(["The same content was rendered at 100%, 75% and 50%. Full bar = 100%. Input = 2× with 32 px white margins.",
                  "Both policies use a glossary and 500 simulated corrections per engine, except GLM prose (61 corrections).",
                  "Scores isolate project edits before document review. Case, punctuation and whitespace are ignored.",
                  "The final panel uses new combinations of similar names. These results do not measure months of human use."],
                 ["同一内容按 100%、75%、50% 渲染。满格为 100%。输入基线为放大两倍并在四周各加 32 像素白边。",
                  "两种策略均使用词库和每款引擎 500 条模拟反馈，普通文档的 GLM 仅有 61 条。",
                  "仅计项目层校对，不含后续通用文档复核。忽略大小写、标点与空格。",
                  "第三组用新的相似名称面板检验误改。这是模拟反馈回放，未跟踪真人长期使用。"])
    for i,t in enumerate(notes):text(pad,656+26*i,t,16,muted)
    return "\n".join(svg+["</g>","</svg>",""])


def description(data,zh):
    result = ("输入、原学习策略、保守策略的英数正确率。" if zh else
              "Alphanumeric accuracy for the input, legacy learning and guarded learning.")
    for group in SETS:
        for k,name in MODELS.items():
            r=data[group][k]
            result+=" "+group+" "+name+" "+" / ".join(f"{accuracy(r,i):.3%}" for i in ("B","E","G"))
    return result


def header(data,zh):
    tag="zh-CN" if zh else "en"
    link=("[反馈实验设计与限制](benchmarks/learning.md) · [六种 OCR 原生与放大对比](#ocr-效果对比)"
          if zh else "[Feedback study and limits](benchmarks/learning.md) · [Six-engine comparison](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
           f'  <source media="(max-width: 600px)" srcset="benchmarks/learning-{tag}-mobile.svg">',
           f'  <img src="benchmarks/learning-{tag}.svg" width="100%" alt="{escape(description(data,zh),quote=True)}">',
           "</picture>","",link,"<!-- ocr-chart:end -->"])


def summary(data,zh):
    tr=lambda a,b:b if zh else a
    lines=[tr("### 0.25 · Feedback replay","### 0.25 · 反馈回放"),"",
           tr("| Source | Engine | Labels | Raw | 2× + pad | Glossary | Feedback | Combined | Guarded |",
              "| 来源 | 引擎 | 反馈数 | 原生 | 放大加边 | 静态词库 | 仅反馈 | 组合学习 | 保守策略 |"),
           "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for group,label in [('natural',tr("Prose","文档")),('cards',tr("Names","名称"))]:
        for key,name in MODELS.items():
            row=data[group][key]
            values=[f"{accuracy(row,k):.4%}" for k in ('A','B','C','D','E','G')]
            lines.append("| "+" | ".join([label,name,str(row['steps'][-1]),*values])+" |")
    lines+=["",tr("All but Raw use the same resized image. The last four add text processing. The guard is opt-in. [Read the method and challenge results](benchmarks/learning.md).",
                   "除原生列外，各列使用相同的放大加边图片。后四列再做文字处理。保守策略需主动启用。[实验方法和相似名称挑战结果](benchmarks/learning.md)。"),"",
            tr("### 0.24 · Earlier independent comparison","### 0.24 · 早期独立对比")]
    return "\n".join(lines)
