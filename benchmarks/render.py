"""Build the bilingual OCR scorecard from per-image edit counts."""
import argparse
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- ocr-comparison:start -->"
END = "<!-- ocr-comparison:end -->"
ENGINES = {"windows":"Windows OCR", "tess":"Tesseract.js", "paddle":"PaddleOCR"}
FIELDS = ["raw","current_only","old_retry","current_retry","model_only","model_retry"]
GROUPS = ["prose-small","prose-normal","prose-resized","code-small","code-normal"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def summarize(data):
    require(data["fields"] == FIELDS, "Check metric order")
    groups = data["groups"]
    require(set(groups) == set(GROUPS), "Missing group")
    results = {}
    for name, images in groups.items():
        peers = groups[name.split("-")[0]+"-small"]
        require(images and images.keys()==peers.keys(), "Unpaired inputs")
        for key, img in images.items():
            require(type(img["chars"]) is int and img["chars"]>0 and
                    img["chars"]==peers[key]["chars"], "Reference mismatch")
            require(re.fullmatch("[0-9a-f]{64}",img["png"]), "Missing image digest")
            require(img["engines"].keys()==ENGINES.keys(), "Missing engine")
            for record in img["engines"].values():
                for metric in ["edits","strict"]:
                    values=record[metric]
                    require(len(values)==len(FIELDS) and all(type(v) is int and v>=0 for v in values),
                            "Invalid edit count")
                require(record["empty"] in (0,1) and type(record["reads"]) is int
                        and record["reads"]>=0, "Invalid coverage data")
                if record["empty"]:
                    require(record["edits"][0]==img["chars"], "Do not drop empty readings")
        summary = {}
        for engine in ENGINES:
            runs = [i["engines"][engine] for i in images.values()]
            counts = [r["edits"] for r in runs]
            summary[engine] = dict(zip(FIELDS,map(sum,zip(*counts))))
            summary[engine].update(
                better=sum(v[3]<v[0] for v in counts),
                worse=sum(v[3]>v[0] for v in counts),
                strict=[sum(r["strict"][i] for r in runs) for i in (0,1,3)],
                reads=sum(r["reads"] for r in runs))
        results[name] = len(images),sum(i["chars"] for i in images.values()),summary
    return results


def accuracy(edits, total):
    """Convert aggregate edit distance to a bounded character accuracy."""
    return max(0, total - edits) / total


def gain(before, after, total, zh):
    # Use the underlying counts, not the displayed two-decimal percentages.
    difference = (min(before, total) - min(after, total)) * 100 / total
    if difference == 0:
        return "持平" if zh else "No change"
    unit = "个百分点" if zh else "pp"
    return f"{difference:+.2f} {unit}".replace("-", "−")


# Static SVG works in a README without scripts, external fonts or chart libraries.
CHART_START = "<!-- ocr-chart:start -->"
CHART_END = "<!-- ocr-chart:end -->"
SERIES = ("raw", "old_retry", "current_retry")


def chart_copy(data, zh):
    count, n, rows = summarize(data)["prose-small"]
    previous, current = data["previous"], data["version"]
    for version in (previous, current):
        require(re.fullmatch(r"[0-9][a-zA-Z0-9.+-]{0,16}", version), "Invalid chart version")
    focus = rows["paddle"]
    before, after = (focus[k] for k in SERIES[1:])
    rate = f"{accuracy(after,n):.2%}"
    label = "PaddleOCR + Skill + " + ("局部重读" if zh else "local retries")
    delta = gain(before, after, n, zh)
    shift = f"{accuracy(before,n):.2%} → {rate}"
    description = (
        f"半尺寸英文正文，{count} 张图，{n:,} 个字符。{label}的字符正确率为 {rate}。"
        f"从 {previous} 到 {current}，{shift}。原生、上版和本版的正确率依次为"
        if zh else
        f"{count} half-scale English screenshots, {n:,} characters. {label} achieved {rate} "
        f"character accuracy. {shift} from {previous} to {current}. "
        "Character accuracy for raw OCR, previous and current versions in order"
    )
    for key, name in ENGINES.items():
        description += " · " + name + " " + " / ".join(f"{accuracy(rows[key][k],n):.2%}" for k in SERIES)
    return count, n, rows, rate, label, shift, delta, description


def chart_svg(data, zh, mobile=False):
    count, n, rows, rate, label, shift, delta, description = chart_copy(data, zh)
    old, new = data["previous"], data["version"]
    model_rate = f"{accuracy(rows['paddle']['model_retry'],n):.2%}"
    def tr(en, cn):
        return cn if zh else en

    w, h = (456, 626) if mobile else (960, 506)
    pad = 22 if mobile else 36
    white, muted, line = "#f6f9ff", "#b6c7da", "#33465e"
    raw, prior, accent = "#a8bbd0", "#aaa3ff", "#53e3c2"
    colors = (raw, prior, accent)
    title = tr("English OCR benchmark", "英文 OCR 实测")
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="title desc">',
           f'<title id="title">{title} · {new}</title>', f'<desc id="desc">{escape(description)}</desc>',
           '<defs><linearGradient id="ink" x2="1" y2="1"><stop stop-color="#132941"/>'
           '<stop offset=".58" stop-color="#101e33"/><stop offset="1" stop-color="#10192d"/></linearGradient></defs>',
           f'<rect width="{w}" height="{h}" rx="18" fill="url(#ink)"/>',
           '<g font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" style="font-variant-numeric:tabular-nums">']
    def text(x, y, value, size=18, color=white, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(value)}</text>')
    def rule(x, y, x2, y2, color=line):
        svg.append(f'<path d="M{x} {y}L{x2} {y2}" stroke="{color}" fill="none"/>')
    def key(x, y, color, value, size):
        svg.append(f'<rect x="{x}" y="{y-10}" width="11" height="11" rx="2" fill="{color}"/>')
        text(x+17, y, value, size, color, 700)
    svg.append(f'<g transform="translate({pad} 20)" fill="none" stroke="{accent}" stroke-width="2.2" stroke-linecap="round">'
               '<path d="M1 7V1H7 M17 1H23V7 M23 17V23H17 M7 23H1V17 M5 12H19"/></g>')
    text(pad+35, 39, title, 20 if mobile else 23, white, 700)
    sample = tr(f"{count} half-scale screenshots · {n:,} characters",
                f"{count} 张半尺寸截图 · {n:,} 个参考字符")
    if mobile:
        text(w-pad,38,"v"+new,16,accent,700,"end")
        text(pad,68,sample,16,muted)
        text(pad,102,label,20,white,700)
        text(pad,158,rate,49 if len(rate)<7 else 37,accent,700)
        text(pad,181,tr("Character accuracy","字符正确率"),16,muted)
        rule(224,120,224,183)
        text(240,147,delta,23 if zh else 28,accent if rows["paddle"]["current_retry"]<=rows["paddle"]["old_retry"] else "#ffb295",700)
        text(240,174,shift,18,white)
        rule(pad,201,w-pad,201)
        text(pad,232,tr("Accuracy · higher is better","字符正确率 · 越高越好"),18,white,700)
        legend=(22,149,293)
        ly=262
        origin, width = 22, 304
    else:
        text(w-pad,39,sample,18,muted,400,"end")
        text(pad,125,rate,61 if len(rate)<7 else 53,accent,700)
        text(282,92,label,23,white,700)
        text(282,124,tr(f"Character accuracy in v{new}",f"v{new} 的字符正确率"),18,muted)
        rule(666,69,666,132)
        text(696,96,delta,29 if zh else 34,accent if rows["paddle"]["current_retry"]<=rows["paddle"]["old_retry"] else "#ffb295",700)
        text(696,126,shift,20,white)
        rule(pad,159,w-pad,159)
        text(pad,194,tr("First pass","首次识别"),16,muted,700)
        text(212,194,tr("Character accuracy · higher is better","字符正确率 · 越高越好"),16,muted,700)
        legend=(587,695,821)
        ly=194
        origin, width = 212, 335
    for x, color, value in zip(legend,colors,(tr("Raw OCR","原生 OCR"),"v"+old,"v"+new)):
        key(x,ly,color,value,15 if mobile else 16)

    # The full track always represents 100%, independent of the other scores.
    for i, engine in enumerate(("paddle","windows","tess")):
        row = rows[engine]
        top = (300+i*89) if mobile else (216+i*74)
        center = top+(18 if mobile else 23)
        if mobile:
            text(pad,top-8,ENGINES[engine],17,white,700)
        else:
            text(pad,center+7,ENGINES[engine],21,white,700)
        for j,(field,color) in enumerate(zip(SERIES,colors)):
            y=top+j*(16 if mobile else 17)
            height=10 if mobile else 12
            length = width * accuracy(row[field], n)
            svg.append(f'<rect x="{origin}" y="{y}" width="{width}" height="{height}" fill="#24364d" rx="2"/>')
            svg.append(f'<rect id="{engine}-{field}" x="{origin}" y="{y}" width="{length:.4f}" '
                       f'height="{height}" fill="{color}" rx="{min(2,length/2):.4f}"/>')
            x = w-pad if mobile else (674,799,924)[j]
            text(x, y+10 if mobile else center+7, f"{accuracy(row[field],n):.2%}",
                 16 if mobile else 21, color, 700 if j==2 else 500,"end")
        if not mobile and i<2:
            rule(pad,top+59,w-pad,top+59,"#273c53")
    if mobile:
        rule(pad,546,w-pad,546)
        text(pad,569,tr("Both versions use the Skill and Paddle retries.","两版均使用 Skill 和 Paddle 局部重读。"),15,muted)
        text(pad,591,tr("Only letters and digits count. Case is ignored.","只统计英文字母和数字，忽略大小写。"),15,muted)
        text(pad,613,tr(f"With the optional model, accuracy is {model_rate}.",
                        f"PaddleOCR 再加可选英文模型后为 {model_rate}。"),15,white)
    else:
        rule(pad,430,w-pad,430)
        text(pad,460,tr("Both versions use the Skill and Paddle retries. Scores count letters and digits, ignoring case.",
                        "两版均使用 Skill 和 Paddle 局部重读。只统计英文字母和数字，忽略大小写。"),17,muted)
        text(pad,485,tr(f"With the optional English model, PaddleOCR + Skill with retries reaches {model_rate} character accuracy.",
                        f"PaddleOCR 再加可选英文模型后，字符正确率为 {model_rate}。"),16,white)
    return "\n".join(svg+["</g>","</svg>",""])


def chart_block(data, zh):
    lang="zh-CN" if zh else "en"
    base=f"benchmarks/ocr-{lang}"
    alt=escape(chart_copy(data,zh)[-1],quote=True)
    return "\n".join([CHART_START, "<picture>",
        f'  <source media="(max-width: 600px)" srcset="{base}-mobile.svg">',
        f'  <img src="{base}.svg" width="100%" alt="{alt}">',
        "</picture>", CHART_END])


def render(data, zh):
    results=summarize(data)
    version,prev=data["version"],data["previous"]
    def tr(en,cn):
        return cn if zh else en

    def winner(group):
        _,n,runs=results[group]
        # One preset for all images. Prefer the simpler setup for an exact tie.
        names={"raw":tr("alone","单独使用"),"current_only":"+ Skill",
               "current_retry":tr("+ Skill + Paddle retries","+ Skill + Paddle 重读"),
               "model_only":tr("+ Skill + English model","+ Skill + 英文模型"),
               "model_retry":tr("+ Skill + Paddle retries + English model","+ Skill + Paddle 重读 + 英文模型")}
        best,i,engine,key=min((v[k],i,e,k) for e,v in runs.items() for i,k in enumerate(names))
        tied = sum(v[k]==best for v in runs.values() for k in names)
        suffix = tr(", tied for best", "，并列最佳") if tied>1 else ""
        return f"**{ENGINES[engine]} {names[key]}**" + tr(f" (**{accuracy(best,n):.2%}** accuracy, {best:,} edits in {n:,} characters{suffix})",
                                                          f"（正确率 **{accuracy(best,n):.2%}**，{n:,} 个字符中有 {best:,} 处编辑差异{suffix}）")

    count,n,runs=results["prose-small"]
    lines=[START,tr("## OCR comparison","## OCR 效果对比"),"",
           tr(f"**{version}** · {count} half-scale English passages · {n:,} reference characters. Higher character accuracy is better.",
              f"**{version}** · {count} 张半尺寸英文正文截图 · {n:,} 个参考字符。字符正确率越高越好。"),"",
           tr("| First pass | Raw OCR | + Skill only | + Paddle retries | + English model | Gain¹ |",
              "| 首次识别 | 原生 OCR | 仅加 Skill | 再加 Paddle 重读 | 再加英文模型 | 正确率变化¹ |"),
           "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for e,label in ENGINES.items():
        r=runs[e]
        cells=[f"{accuracy(r[k],n):.2%}" for k in ("raw","current_only","current_retry","model_retry")]
        lines.append("| "+" | ".join([label,*cells,gain(r["raw"],r["current_retry"],n,zh)])+" |")
    lines.extend(["",tr("¹ Each step adds to the last. Gain compares Skill + Paddle retries with raw OCR in percentage points (pp), before the optional model. Windows and Tesseract.js use a second engine for those retries.",
                        "¹ 从左到右逐步加功能。表中变化为「Skill + Paddle 重读」相对原生 OCR 的正确率变化，不含可选英文模型。Windows 和 Tesseract.js 的重读列都引入了第二个引擎。"),"",
                  tr("- Best on the half-scale images — ","- **直接读半尺寸图**，本组最佳为 ")+winner("prose-small")+tr(".","。"),
                  tr("- Best on the original 100% render — ","- **原尺寸截图**，本组最佳为 ")+winner("prose-normal")+tr(".","。"),
                  tr("- Best after enlarging the same images 2× with 32 px of white padding — ",
                     "- **同一批小图先放大 2 倍，四周加 32 像素白边**，本组最佳为 ")+winner("prose-resized")+tr(".","。"),"",
                  tr("The benchmark runs the Python pipeline shared by the Skill and library, with no manual fixes or prior feedback. [Method and update guide](benchmarks/README.md).",
                     "实测运行 Skill 与 Python 库共用的校对流程，不加人工改字或历史反馈。[测试方法与更新说明](benchmarks/README.md)。"),"",
                  "<details><summary>"+tr("Original size, enlarged images, code and previous version",
                      "展开查看原尺寸、放大输入、代码和上一版对照")+"</summary>","",
                  tr("Counts are character edits. Both versions can call the same Paddle line model. Better and worse count images compared with raw OCR.",
                     "数字为字符编辑数。两版均可调用同一 Paddle 行模型。改善和退化按新版加重读相对原生 OCR 的逐图净变化统计。"),"",
                  tr(f"| Input | Engine | Raw | Skill only | {prev} + retries | {version} + retries | Better / worse |",
                     f"| 输入 | 引擎 | 原生 | 仅加 Skill | {prev} 加重读 | {version} 加重读 | 改善 / 退化 |"),
                  "| --- | --- | ---: | ---: | ---: | ---: | ---: |"])
    labels=[tr("Prose 50%","正文 50%"),tr("Prose 100%","正文 100%"),tr("Prose 50% enlarged","正文 50% 再放大"),
            tr("Code 50%","代码 50%"),tr("Code 100%","代码 100%")]
    for k,label in zip(GROUPS,labels):
        size,_,variants=results[k]
        for e,engine in ENGINES.items():
            r=variants[e]
            vals=[f"{r[field]:,}" for field in FIELDS[:4]]
            lines.append("| "+" | ".join([f"{label} ({size})",engine,*vals,f"{r['better']} / {r['worse']}"])+" |")
    lines.extend(["",tr("The headline metric ignores whitespace, case and punctuation. Code may still fail to parse. [Full results and ties](benchmarks/results.md).",
                        "主指标忽略空白、大小写和标点，不能判断代码是否可运行。[完整结果、并列情况和标点评分](benchmarks/results.md)。"),"",
                  "</details>",END])
    return "\n".join(lines)


def details(data):
    lines=["# Engine results · 引擎实测","",f"{data['version']} · {data['date']} · [Method · 方法](README.md)","",
           "Each column is a fixed pipeline for the whole group. Bold indicates the lowest count, including ties.",
           "每列都对整组图片使用固定流程。粗体标出各组最低编辑数，包括并列。",
           "", "R = Skill + Paddle retries · Skill 加 Paddle 重读。M = optional English model · 可选英文模型。",
           "", "Strict counts keep punctuation and case, ignoring whitespace. The last column counts line recognition calls.",
           "严格口径保留标点和大小写，忽略空白。最后一列为 R 的实际重读行数。"]
    groups=summarize(data)
    for group in GROUPS:
        count,n,runs=groups[group]
        keys=["raw","current_only","model_only","current_retry","model_retry"]
        best=min(r[k] for r in runs.values() for k in keys)
        lines.extend(["",f"## {group} · {count} images · {n:,} characters","",
                    "| Engine | Raw | Skill | Skill + M | R | R + M | Strict (raw / Skill / R) | Reads |",
                    "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
        for e,label in ENGINES.items():
            row=runs[e]
            cells=[f"**{row[k]:,}**" if row[k]==best else f"{row[k]:,}" for k in keys]
            lines.append("| "+" | ".join([label,*cells," / ".join(f"{v:,}" for v in row["strict"]),str(row["reads"])])+" |")
    return "\n".join(lines)+"\n"


def update(check=False):
    data=json.loads((ROOT/"benchmarks/english.json").read_text("utf8"))
    package=(ROOT/"pyproject.toml").read_text("utf8")
    match=re.search(r'^version = "([^"]+)"',package,re.M)
    require(match and match.group(1)==data["version"], "Refresh the measurements for this version")
    changes={ROOT/"benchmarks/results.md":details(data)}
    for file,zh in [("README.md",False),("README.zh-CN.md",True)]:
        path=ROOT/file
        text=path.read_text("utf8")
        require(text.startswith(CHART_START) and text.count(CHART_START)==text.count(CHART_END)==1,
                "The chart must be the first README block")
        text=chart_block(data,zh)+text[text.index(CHART_END)+len(CHART_END):]
        for mobile in (False, True):
            tag = "zh-CN" if zh else "en"
            filename = f"ocr-{tag}" + ("-mobile" if mobile else "") + ".svg"
            changes[ROOT/"benchmarks"/filename] = chart_svg(data,zh,mobile)
        require(text.count(START)==text.count(END)==1 and text.index(START)<text.index(END),
                "Benchmark markers missing or duplicated")
        changes[path]=text[:text.index(START)]+render(data,zh)+text[text.index(END)+len(END):]
    for path,new in changes.items():
        if not path.exists() or new!=path.read_text("utf8"):
            require(not check, f"Stale {path.name}. Run python benchmarks/render.py")
            path.write_bytes(new.encode("utf8"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    update(parser.parse_args().check)
