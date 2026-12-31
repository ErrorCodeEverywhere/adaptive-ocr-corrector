"""The chart counts useful review proposals. Accuracy remains a separate measure."""
from html import escape


def validate(data):
    for name in ("previous","new","single"):
        group = data[name]
        if not 0 <= group["available"] <= group["pool"]:
            raise ValueError("Invalid review pool")
        for series in ("ranked","fifo","random"):
            row = group[series]
            if len(row)!=3 or row!=sorted(row):
                raise ValueError("Invalid cumulative counts")
            for k,v in zip((5,10,20),row):
                if not 0 <= v <= min(k,group["available"]):
                    raise ValueError("Review budget exceeded")
    for e in ("glm","tess"):
        r=data["new"][e]
        if not 0 <= r["project"] <= r["n"] or not 0 <= r["enlarged"] <= r["n"]:
            raise ValueError("Invalid distance")
    return data


def chart(data, zh, mobile):
    width,height=(420,566) if mobile else (960,396)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102237"/>']
    def label(x,y,value,size=14,ink="#D2E2F4",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{ink}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')
    label(18,32,"0.28 · 先看哪些词？" if zh else "0.28 · Which words to review first?",20,"#FFFFFF",700)
    label(18,58,"可改对的词位数 · 越高越好" if zh else "Useful suggestions found · higher is better",15,"#73EDD2",700)
    label(18,82,"同样的复核次数，比较原顺序与新排序" if zh else "Same review budget, two ways to order the list")
    headings=["前 5 条","前 10 条","前 20 条"] if zh else ["Top 5","Top 10","Top 20"]
    start,span=(107,98) if mobile else (336,200)
    for j,v in enumerate(headings):
        label(start+span*(j+.5),116,v,14,"#FFFFFF",700,"middle")
    for i,(key,title) in enumerate(zip(("single","new","previous"),
            ["新图 · 每张只选一个尺寸，30 次平均","新图 · 三档合并，476 条候选","旧图 · 三档合并，486 条候选"] if zh else
            ["New · one size per panel, 30 draws","New · all sizes, 476 candidates","Prior · all sizes, 486 candidates"])):
        top=129+i*(129 if mobile else 76)
        parts.append(f'<path d="M16 {top} H{width-16}" stroke="#455972"/>')
        label(18,top+(23 if mobile else 41),title,14,"#F9FCFF",700)
        for j,(method,caption,ink) in enumerate([("fifo","原顺序" if zh else "Input order","#BBCCE0"),
                                                  ("ranked","新排序" if zh else "Ranked","#69E5C1")]):
            y=top+(51+39*j if mobile else 24+31*j)
            label(18 if mobile else 248,y,caption,14,ink,700)
            for k,(value,limit) in enumerate(zip(data[key][method],(5,10,20))):
                x=start+span*(k+.5)
                label(x,y,f"{value:g}",15,ink,700,"middle")
                for fraction,color in ((1,"#354B64"),(value/limit,ink)):
                    parts.append(f'<rect x="{x-span*.4}" y="{y+6}" width="{span*.8*fraction:.4f}" height="5" rx="2" fill="{color}"/>')
    label(18,height-17,"满条表示每条都能改对 · 合成英文面板" if zh else "Full bar = every check helps · synthetic English",13)
    return "\n".join(parts+["</svg>",""])


def header(data, zh):
    tag = "zh-CN" if zh else "en"
    row=data["single"]
    note=(f"每张面板只选一个尺寸时，检查前 20 条平均能找到 {row['ranked'][-1]} 处可修正的拼写，原顺序为 {row['fifo'][-1]} 处。排序不会自动改字。三档合并时，同一内容会重复出现。"
          if zh else f"With one size per panel, the first 20 checks found {row['ranked'][-1]} useful suggestions on average, up from {row['fifo'][-1]} in input order. Ranking leaves OCR text unchanged. Pooled batches repeat the same content at three sizes.")
    alt=("复核收益" if zh else "Useful proposals per review budget") + " · " + " / ".join(str(v) for v in row["ranked"])
    link=("[排序方法和限制](benchmarks/queue28.md) · [英数正确率](#ocr-效果对比)" if zh else
          "[Method and limits](benchmarks/queue28.md) · [OCR accuracy](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/queue28-{tag}-mobile.svg">',
        f'  <img src="benchmarks/queue28-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data, zh):
    lines=["### 0.28 · 复核顺序" if zh else "### 0.28 · Review order","",
           ("每张新面板随机选一档，按尺寸均分，重复 30 次。表中为两款引擎合计复核固定条数时，能完整改对的平均词位数。"
            if zh else "Each of 30 draws selects one size per new panel, equally split across sizes. Counts are mean exact fixes available for a shared budget across two engines."),"",
           "| 检查条数 | 原顺序 | 随机期望 | 新排序 |" if zh else "| Checks | Input order | Random expectation | Ranked |",
           "|---:|---:|---:|---:|"]
    for j,k in enumerate((5,10,20)):
        lines.append("| "+str(k)+" | "+" | ".join(f'{data["single"][s][j]:.2f}' for s in ("fifo","random","ranked"))+" |")
    lines+=["","| 新面板 | 放大加边 | 0.27 严格 | 0.28 排序后，确认前 |" if zh else
            "| New panels | Padded 2× | 0.27 precision | 0.28 before confirmation |",
            "|---|---:|---:|---:|"]
    for engine,name in (("glm","GLM-OCR"),("tess","Tesseract.js")):
        row=data["new"][engine]
        lines.append("| "+name+" | "+" | ".join(f'{1-row[k]/row["n"]:.3%}' for k in ("enlarged","project","project"))+" |")
    lines+=["",("新面板只测了放大加边输入，每款引擎三档共 60,273 个英数字符。原图对照见下方旧测试。"
               if zh else "The new trial used only enlarged, padded images, with 60,273 alphanumeric characters per engine. The earlier study below includes native OCR."),"",
            "[Method / 实验方法](benchmarks/queue28.md) · [Python / Skill](skills/ocr-context-corrector/references/queue.md)"]
    return "\n".join(lines)
