"""Matched six-reader page evaluation. No model dependencies required to render it."""
import json
from html import escape
from pathlib import Path

COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
NAMES = {"glm":"GLM-OCR", "tess":"Tesseract.js", "vl":"PaddleOCR-VL-1.8",
         "paddle":"PP-OCRv5", "windows":"Windows OCR", "qwen":"Qwen3-VL-2B"}
SIZES = ("100", "75", "50", "all")
MODES = ("raw", "zoom", "old", "now")


def rate(row):
    return 1 - row["errors"]/row["n"]


def validate(data):
    if data["version"]!="0.41.0a1" or set(data["results"])!=set(NAMES):
        raise ValueError("Missing reader or wrong version")
    for key in NAMES:
        records=data["results"][key]
        for group,count in (("all",48),("prose",24),("curly",12),("straight",12)):
            for mode in MODES:
                rows=records[group][mode]
                for size in SIZES:
                    r=rows[size]
                    if r["images"]!=count*(3 if size=="all" else 1):
                        raise ValueError("Unexpected sample size")
                    if r["n"]!=data["results"]["glm"][group]["raw"][size]["n"] or not r["n"]:
                        raise ValueError("Unpaired reference")
                    if r["better"]+r["worse"]>r["images"] or r["exact"]>r["images"]:
                        raise ValueError("Inconsistent paired results")
                    if mode in ("old", "now") and r["miss"]+r["review"]-r["false_alarm"]+r["exact"]!=r["images"]:
                        raise ValueError("Inconsistent review counts")
                    if not 0<r["seconds"]<86400 or not 0<r["median_ms"]<=r["p95_ms"]:
                        raise ValueError("Invalid time")
                    for k,v in r.items():
                        if k in ("seconds","median_ms","p95_ms"):
                            continue
                        if type(v) is not int or v<0:
                            raise ValueError("Invalid count")
                        if size=="all" and v!=sum(rows[s][k] for s in SIZES[:-1]):
                            raise ValueError("Scale totals do not add up")
                        if group=="all" and v!=sum(records[g][mode][size][k] for g in ("prose","curly","straight")):
                            raise ValueError("Source totals do not add up")
        if records["all"]["now"]["all"]["n"]!=28956:
            raise ValueError("Different source set")
    return data


def labels(zh):
    return ("原图直读","仅放大 2×","0.40 按需","0.41 按需") if zh else ("Direct","2× only","0.40 smart","0.41 smart")


def chart(d,zh,mobile,*,columns=MODES,headings=None,title=None,footer=None):
    width=426 if mobile else 1024
    left=70 if mobile else 226
    gap=213 if mobile else 163
    top=122 if mobile else 155
    step=(width-left-12)/4
    height=top+gap*6+94
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Arial, Microsoft YaHei, sans-serif">',
           f'<rect width="{width}" height="{height}" rx="16" fill="#0F2136"/>']

    def t(x,y,label,size=15,c="#C7D9EC",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(label)}</text>')

    def line(y):
        parts.append(f'<path d="M14 {y} H{width-14}" stroke="#365069"/>')

    t(16,32,title or ("六引擎 · 英文 OCR 正确率" if zh else "English OCR · Six local readers"),21,"white",700)
    t(16,59,"同批 48 张原图 × 3 档 · 每个引擎 144 张" if zh else "48 originals × 3 scales · 144 inputs per reader",15)
    t(16,83,"计入符号和大小写，仅忽略空白。" if zh else "Case and symbols count. Whitespace is ignored.",14)
    line(100)

    def head(y):
        t(14,y,"尺寸" if zh else "Scale",13 if mobile else 16)
        for j,name in enumerate(headings or labels(zh)):
            t(left+(j+.5)*step,y,name,13 if mobile else 16,"#C9DDEF" if j<3 else "#76F0D3",700,"middle")
    if not mobile:
        head(127)
    for i,(key,name) in enumerate(NAMES.items()):
        y=top+i*gap
        color=COLORS[key]
        if i:
            line(y-11)
        t(14,y+10,name,16 if mobile else 18,color,700)
        modes=d["results"][key]["all"]
        a=rate(modes["raw"]["all"])
        b=rate(modes[columns[-1]]["all"])
        gain=(b-a)*100
        delta=f"{gain:+.2f} pp"
        t(width-16,y+10,("较原图 " if zh else "vs direct ")+delta,13 if mobile else 15,color,600,"end")
        if mobile:
            head(y+34)
        for k,size in enumerate(SIZES):
            pos=y+(59 if mobile else 40)+k*(43 if mobile else 33)
            title=("合计" if zh else "All") if size=="all" else size+"%"
            t(14,pos,title,14 if mobile else 15,"white" if k==3 else "#B7CADF",700 if k==3 else 400)
            for j,mode in enumerate(columns):
                val=rate(modes[mode][size])
                x=left+(j+.5)*step
                label=f"{val:.2%}" if val>=0 else "0%*"
                t(x,pos,label,13 if mobile else 16,"#FFFFFF" if j<3 else "#87F4D8",700,"middle")
                for frac,ink in [(1,"#354D66"),(max(0,val),color)]:
                    parts.append(f'<rect x="{x-step*.435:.3f}" y="{pos+6}" width="{step*.87*frac:.5f}" height="5" rx="2" fill="{ink}"/>')
    y=height-88
    line(y)
    t(14,y+24,"满条 = 100% · pp 表示百分点 · 仅放大不加白边" if zh else "Full bar = 100%. pp = percentage points. 2× has no border.",13)
    t(14,y+47,"各行只调用标明的引擎。正文与双栏各占一半。" if zh else "One engine per row. Half prose, half two-column images.",13)
    t(14,y+70,footer or ("0.40 和 0.41 均开启按需分区。" if zh else "0.40 and 0.41 use smart page mode."),13)
    return "\n".join(parts+["</svg>",""])


def header(d,zh):
    tag="zh-CN" if zh else "en"
    alt="六个 OCR 引擎 · 相同图片对比" if zh else "Six OCR engines on identical images"
    winner=max(NAMES,key=lambda k:rate(d["results"][k]["all"]["now"]["all"]))
    best=d["results"][winner]["all"]["now"]["all"]
    note=(f"本组最高分为 **{NAMES[winner]} + 0.41**，含符号正确率 **{rate(best):.2%}**，{best['exact']}/144 张全对。每行只调用一个引擎。0.41 的分区、引号预览和复核功能由 Python 库执行。"
          if zh else f"**{NAMES[winner]} + 0.41** led this set at **{rate(best):.2%}** with {best['exact']}/144 images exact. Each row uses one engine. The Python library handles page layout, quote previews and review flags.")
    note += (" **1.0.0rc4** 沿用 0.41 的识别逻辑。上图为 0.41 的实测，另见 [RC1 正文回归结果](benchmarks/rc1.md)。"
             if zh else " **1.0.0rc4** keeps the 0.41 reader. The chart shows the 0.41 measurements. See the earlier [RC1 prose regression](benchmarks/rc1.md).")
    link=("[速度与方法](benchmarks/six41.md) · [Windows 本地运行](skills/ocr-context-corrector/references/vision.md#windows-runtime) · [历次结果](#ocr-效果对比)" if zh else
          "[Timings and methods](benchmarks/six41.md) · [Windows setup](skills/ocr-context-corrector/references/vision.md#windows-runtime) · [Previous results](#ocr-comparison)")
    button = ("**[下载完整版 Full Package · Windows x64](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/01-adaptive-ocr-1.0.0rc4-full-win-x64.zip)** · [如何安装](#如何安装) · [项目学习](installer/LEARNING.md#用自己的词校对)"
              if zh else "**[Download Full Package · Windows x64](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/01-adaptive-ocr-1.0.0rc4-full-win-x64.zip)** · [How to install](#how-to-install) · [Learning](installer/LEARNING.md)")
    return "\n".join(["<!-- ocr-chart:start -->",button,"","<picture>",
            f'  <source media="(max-width: 600px)" srcset="benchmarks/six41-{tag}-mobile.svg">',
            f'  <img src="benchmarks/six41-{tag}.svg" width="100%" alt="{alt}">',
            "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(d,zh):
    lines=["### 0.41 · 六引擎同图实测" if zh else "### 0.41 · Six readers on matched inputs","",
           ("每个引擎均处理全部 144 张图片，预热后轮换四种配置。时间为 0.41 按需处理总秒数。部分时段有其他任务运行，耗时不可用于速度排名。"
            if zh else "Each reader processed all 144 images with four policies in rotating order after warm-up. Seconds cover 0.41 smart mode. Other work overlapped part of the run, so timings cannot rank readers."),"",
           ("| 引擎 | 原图 | 放大 2× | 0.40 | 0.41 | 全对 / 144 | 总秒数 |" if zh else
            "| Reader | Direct | 2× | 0.40 | 0.41 | Exact / 144 | Seconds |"),"|---|---:|---:|---:|---:|---:|---:|"]
    for key,name in NAMES.items():
        runs=d["results"][key]["all"]
        metrics=[f"{rate(runs[k]['all']):.3%}" for k in MODES]
        current=runs["now"]["all"]
        lines.append("| "+" | ".join([name,*metrics,str(current["exact"]),f'{current["seconds"]:.2f}'])+" |")
    lines.extend(["","[Results and limitations / 分项结果与局限](benchmarks/six41.md) · [Data / 数据](benchmarks/six41.json)",""])
    return "\n".join(lines)
