"""Three-scale accuracy and the incremental cost of table review."""
import json
from html import escape
from pathlib import Path

COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
ENGINES = {"glm":"GLM-OCR","tess":"Tesseract.js"}
SCALES = ("100","75","50","all")


def validate(data):
    for engine in ENGINES:
        rows=data[engine]
        for size in SCALES:
            row=rows[size]
            if row["n"]!=(25050 if size=="all" else 8350):
                raise ValueError("Unexpected denominator")
            for k in ("native","base","full","smart","full_calls","smart_calls"):
                if type(row[k]) is not int or not 0 <= row[k] <= row["n"]:
                    raise ValueError("Invalid score or call count")
                if size=="all" and row[k]!=sum(rows[s][k] for s in SCALES[:-1]):
                    raise ValueError("Mismatched totals")
            if row["smart_calls"]>row["full_calls"]:
                raise ValueError("Smart mode cannot request more crops")
        if not all(len(rows["time"][k])==3 and min(rows["time"][k])>0
                   for k in ("base","full","smart")):
            raise ValueError("Expected three positive times")
    return data


def rate(row,k):
    return f'{1-row[k]/row["n"]:.3%}'


def times(data,e):
    return [sorted(data[e]["time"][k])[1] for k in ("base","full","smart")]


def chart(data,zh,mobile):
    width,height=(420,1000) if mobile else (960,710)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102237"/>']
    def t(x,y,label,size=14,ink="#D0E1F3",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{ink}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(label))}</text>')
    def line(y):
        parts.append(f'<path d="M16 {y} H{width-16}" stroke="#3C5269"/>')
    t(16,31,"0.31 · 表格按需重读" if zh else "0.31 · Selective table retries",21,"white",700)
    t(16,57,"119 行新样本 × 3 档 · 英数正确率越高越好" if zh else "119 new rows × 3 sizes · higher is better",14)
    t(16,81,"0.29 放大 2 倍加白边 · 0.30 完整重读" if zh else "0.29 padded 2× · 0.30 full table retries",14)
    t(16,104,"0.31 按需重读 · 每档 8,350 个英数字符" if zh else "0.31 smart retries · 8,350 characters per size",14,"#FFD485")
    start,span=(10,100) if mobile else (190,188)
    captions=["原生","0.29 放大","0.30 完整","0.31 按需"] if zh else ["Native","0.29 (2×)","0.30 full","0.31 smart"]
    for j,title in enumerate(captions):
        t(start+span*(j+.5),137,title,14,"#F6FAFF" if j<3 else "#73EDD2",700,"middle")
    for i,size in enumerate(SCALES):
        for k,(e,name) in enumerate(ENGINES.items()):
            row=data[e][size]
            top=150+(i*2+k)*(81 if mobile else 48)
            if not k:line(top)
            label=("合计" if zh else "All") if size=="all" else size+"%"
            t(16,top+(21 if mobile else 28),label,14,"white",700)
            t(72,top+(21 if mobile else 28),name,14,COLORS[e],700)
            for j,key in enumerate(("native","base","full","smart")):
                x,y=start+span*(j+.5),top+(46 if mobile else 21)
                t(x,y,rate(row,key),15,"#73EDD2" if j==3 else "#E8F0F9",700,"middle")
                for pct,color in ((1,"#3B5066"),(1-row[key]/row["n"],COLORS[e])):
                    parts.append(f'<rect x="{x-span*.41}" y="{y+8}" width="{span*.82*pct:.5f}" height="5" rx="2" fill="{color}"/>')
    top=800 if mobile else 536
    line(top)
    t(16,top+26,"保持相同文字输出，减少重读" if zh else "Same output, fewer retries",16,"white",700)
    t(16,top+49,"额外调用 · 357 张图" if zh else "Extra calls · 357 images",13)
    t(223 if mobile else 495,top+49,"用时 · 61 张原尺寸图" if zh else "Time · 61 full-size crops",13)
    for i,(e,name) in enumerate(ENGINES.items()):
        y=top+76+i*(43 if mobile else 32)
        r=data[e]["all"]
        _,full,smart=times(data,e)
        t(16,y,name,14,COLORS[e],700)
        t(118 if mobile else 200,y,f'{r["full_calls"]} → {r["smart_calls"]}',14,"white",700)
        t(223 if mobile else 495,y,f'{full:.2f} s → {smart:.2f} s',14,"white",700)
        if not mobile:
            t(785,y,f'−{1-smart/full:.1%}',14,"#73EDD2",700)
    t(16,height-19,"满条为 100% · 用时取三轮中位数" if zh else "Full bar = 100% · time is the median of three runs",13)
    return "\n".join(parts+["</svg>",""])


def header(data,zh):
    tag="zh-CN" if zh else "en"
    alt=("原生、放大、完整重读、按需重读" if zh else "Native, enlarged, full and smart retries")
    for e,name in ENGINES.items():
        alt+=" · "+name+" "+" / ".join(rate(data[e]["all"],k) for k in ("native","base","full","smart"))
    note=("按需重读与完整重读在 357 张新图上逐张输出相同的文字。需要逐格检查或担心漏读时，请保留完整模式。" if zh else
          "Smart and full retries returned identical text on all 357 new images. Use full retries when you need individual cell readings or want to minimize missed omissions.")
    link=("[方法与耗时](benchmarks/schedule31.md) · [历次正确率](#ocr-效果对比)" if zh else
          "[Method and timing](benchmarks/schedule31.md) · [Earlier results](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/schedule31-{tag}-mobile.svg">',
        f'  <img src="benchmarks/schedule31-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data,zh):
    lines=["### 0.31 · 表格按需重读" if zh else "### 0.31 · Selective table retries","",
           "| 引擎 | 尺寸 | 原生 | 0.29 放大 | 0.30 完整 | 0.31 按需 | 额外调用 |" if zh else
           "| Engine | Size | Native | 0.29 padded 2× | 0.30 full | 0.31 smart | Extra calls |",
           "|---|---|---:|---:|---:|---:|---:|"]
    for e,name in ENGINES.items():
        for size in SCALES:
            r=data[e][size]
            label=("合计" if zh else "All") if size=="all" else size+"%"
            lines.append("| "+" | ".join([name,label]+[rate(r,k) for k in ("native","base","full","smart")]
                         +[f'{r["full_calls"]} → {r["smart_calls"]}'])+" |")
    lines+=["",("另用 61 张原尺寸图交替计时，单位为秒，取三轮总耗时的中位数。" if zh else
                  "A separate timing run used 61 full-size crops. Times are median batch seconds across three rotating runs."),"",
            "| 引擎 | 放大 | 完整 | 按需 | 较完整节省 | 相对放大开销 |" if zh else
            "| Engine | Padded 2× | Full | Smart | Saved vs full | Overhead vs 2× |","|---|---:|---:|---:|---:|---:|"]
    for e,name in ENGINES.items():
        b,f,s=times(data,e)
        lines.append(f"| {name} | {b:.2f} | {f:.2f} | {s:.2f} | {1-s/f:.1%} | {s/b-1:+.1%} |")
    lines+=["","[Method / 方法](benchmarks/schedule31.md) · [Python / Skill](skills/ocr-context-corrector/references/cells.md)"]
    return "\n".join(lines)
