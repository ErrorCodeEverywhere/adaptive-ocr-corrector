"""Build the bilingual OCR scorecard from per-image edit counts."""
import argparse
import runpy
from html import escape
import json
from pathlib import Path
import re

COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_text("utf8"))

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- ocr-comparison:start -->"
END = "<!-- ocr-comparison:end -->"
ENGINES = {"windows":"Windows OCR", "tess":"Tesseract.js", "paddle":"PaddleOCR"}
FIELDS = ["raw","current_only","old_retry","current_retry","model_only","model_retry"]
GROUPS = ["prose-normal","prose-medium","prose-small","prose-resized","code-small","code-normal"]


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


SIZES = (
    ("prose-normal", "100%", 16, "762–802 × 104–185", "Original", "原尺寸"),
    ("prose-medium", "75%", 12, "572–602 × 78–139", "Medium", "中等尺寸"),
    ("prose-small", "50%", 8, "381–401 × 52–93", "Tiny text stress test", "小字压力测试"),
)


AUTO_FIELDS = ("raw", "previous", "prepared", "solo", "hybrid")
AUTO_SIZES = (
    ("100", "100%", "14–16", "Original", "原尺寸"),
    ("75", "75%", "12", "Medium", "中等尺寸"),
    ("50", "50%", "6–8", "Tiny text", "小字压力测试"),
)


def paired_summary(data):
    """Reject missing or mismatched samples before generating release figures."""
    require(tuple(data["fields"]) == AUTO_FIELDS, "Check column order")
    scales = data["scales"]
    require(set(scales) == {"100", "75", "50"}, "Check render scales")
    references = {k: v["n"] for k, v in scales["100"].items()}
    require(len(references) == 500 and sum(references.values()) == 139858, "Check paired set")
    seen, result = set(), {}
    for size, rows in scales.items():
        require({k: v["n"] for k,v in rows.items()} == references, "Mismatched passages")
        runs = {engine: dict.fromkeys(AUTO_FIELDS, 0) for engine in ENGINES}
        for item in rows.values():
            require(type(item["n"]) is int and item["n"] > 0, "Invalid reference length")
            digest = item["sha"]
            require(re.fullmatch("[a-f0-9]{64}", digest) and digest not in seen, "Duplicate or invalid frame")
            seen.add(digest)
            require(set(item["engines"]) == set(ENGINES), "Missing engine")
            for engine, values in item["engines"].items():
                require(len(values) == len(AUTO_FIELDS), "Missing score")
                for field, edits in zip(AUTO_FIELDS, values):
                    require(type(edits) is int and edits >= 0, "Invalid distance")
                    runs[engine][field] += edits
        result[size] = (len(rows), sum(references.values()), runs)
    return result


def paired_table(data, zh):
    def tr(en,cn):
        return cn if zh else en
    rows = paired_summary(data)
    lines = [START, tr("## OCR comparison", "## OCR 效果对比"), "",
             *chart_block(data,zh).splitlines()[1:-1], "",
             tr("The same 500 English passages at each scale. Each row covers 139,858 letters and digits. Higher is better.",
                "每档 500 段相同的英文正文，共 139,858 个参考英数字符。正确率越高越好。"), "",
             tr("| Scale | Engine | Raw | Prior¹ | Prepared | Single engine | With Paddle retries |",
                "| 比例 | 引擎 | 原生 | 上版¹ | 仅预处理 | 单引擎复核 | 加 Paddle 重读 |"),
             "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for size, scale, *_ in AUTO_SIZES:
        count, total, engines = rows[size]
        for key in ("paddle","windows","tess"):
            row = engines[key]
            best = min(row.values())
            cells = [f"{accuracy(row[k],total):.3%}" for k in AUTO_FIELDS]
            cells = [f"**{v}**" if row[k] == best else v for k,v in zip(AUTO_FIELDS,cells)]
            lines.append("| " + " | ".join([scale, ENGINES[key], *cells]) + " |")
    lines.extend(["",
        tr("¹ Prior uses 0.19.1a1 auto for PaddleOCR and 0.18.0a1 with line retries for Windows and Tesseract.js. Those two had no 0.19.1 image adapter.",
           "¹ PaddleOCR 的上版为 0.19.1a1 自动模式。Windows 和 Tesseract.js 当时还没有图片适配器，使用 0.18.0a1 加重读作为基线。"), "",
        tr("Prepared shows the single engine’s first reading after image selection. The next column adds layout and text review. With Paddle retries, Windows keeps tiny text at its original scale so the reader can recover missing lines. This changes the first pass, too.",
           "仅预处理列是单引擎选图后的首次识别，随后一列加入版面和文字复核。启用 Paddle 重读后，Windows 对小字保留原尺寸以便恢复漏行，因此首次识别也会改变。"), "",
        tr("These are tightly cropped paragraphs from Python documentation and books. The router was adjusted on this set. Margins affect the raw score. This regression test excludes case, punctuation and spaces. [Method and limitations](benchmarks/README.md) · [Earlier fixed-input tests](benchmarks/results.md)",
           "样本是从 Python 文档和英文书籍紧贴段落裁出的截图，边距会影响原生分数。选图规则曾用本批数据调整，属于回归测试。主指标忽略大小写、标点和空白。[方法和限制](benchmarks/README.md) · [早期固定输入测试](benchmarks/results.md)"), "", END])
    return "\n".join(lines)


def chart_copy(data, zh):
    if "scales" in data:
        groups = paired_summary(data)
        desc = ("500 段英文，原生、单引擎、加 Paddle 重读。" if zh else
                "500 English passages. Raw, single engine and Paddle retries.")
        for key, scale, *_ in AUTO_SIZES:
            _, total, runs = groups[key]
            desc += " " + scale
            for engine, name in ENGINES.items():
                desc += " · " + name + " " + " / ".join(
                    f"{accuracy(runs[engine][k], total):.3%}" for k in ("raw","solo","hybrid"))
        return desc
    groups = summarize(data)
    n, total, _ = groups["prose-normal"]
    desc = (f"同一组 {n} 段英文，{total:,} 个参考字符。原生、上版、本版正确率。两版均启用 Paddle 局部重读。"
            if zh else f"Same {n} English passages, {total:,} characters. Raw, prior and current accuracy. Both versions use Paddle line retries.")
    for group, scale, height, _, en, cn in SIZES:
        desc += f" {cn if zh else en} {scale} ({height} px)"
        for key, label in ENGINES.items():
            row = groups[group][2][key]
            desc += " · " + label + " " + " / ".join(f"{accuracy(row[k],total):.2%}" for k in SERIES)
    return desc


def chart_svg(data, zh, mobile=False):
    paired = "scales" in data
    groups = paired_summary(data) if paired else summarize(data)
    count, total, _ = groups["100" if paired else "prose-normal"]
    old, new = data.get("previous","0"), data["version"]
    sizes = [(g,s,h,"",en,cn) for g,s,h,en,cn in AUTO_SIZES] if paired else SIZES
    series = ("raw","solo","hybrid") if paired else SERIES
    for version in (old, new):
        require(re.fullmatch(r"[0-9][a-zA-Z0-9.+-]{0,16}", version), "Invalid chart version")

    def tr(a, b):
        return b if zh else a

    width, height = (460, 792) if mobile else (960, 668)
    pad = 19 if mobile else 32
    white, muted, line = "#f6f9ff", "#c0cfe0", "#334861"
    colors = ("#b3c6db", "#b5afff", "#56e6c4")
    title = tr("English OCR · Fixed inputs", "英文 OCR · 固定输入正确率")
    if paired:
        title = tr("English OCR", "英文 OCR 正确率") + " · v" + new
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc">',
           f'<title id="title">{title} · {new}</title>', f'<desc id="desc">{escape(chart_copy(data,zh))}</desc>',
           '<defs><linearGradient id="ink" x2="1" y2="1"><stop stop-color="#132941"/>'
           '<stop offset="1" stop-color="#10192d"/></linearGradient></defs>',
           f'<rect width="{width}" height="{height}" rx="18" fill="url(#ink)"/>',
           '<g font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" style="font-variant-numeric:tabular-nums">']

    def text(x, y, value, size=18, color=white, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(value)}</text>')

    def rule(y):
        svg.append(f'<path d="M{pad} {y}H{width-pad}" stroke="{line}" fill="none"/>')

    text(pad,39,title,22 if mobile else 27,white,700)
    sample = tr(f"Same {count} passages · {total:,} characters",f"同一组 {count} 段正文 · {total:,} 个参考字符")
    text(pad if mobile else width-pad,66 if mobile else 38,sample,16 if mobile else 18,
         muted,400,"start" if mobile else "end")
    text(pad,102 if mobile else 80,tr("Engine","首次识别"),16,muted,700)
    origins = (143,248,353) if mobile else (221,466,711)
    span = 86 if mobile else 214
    labels = ((tr("Raw","原生"),tr("Single","单引擎"),tr("+ Paddle","+ 重读"))
              if paired else (tr("Raw OCR","原生 OCR"),"v"+old,"v"+new))
    for i, name in enumerate(labels):
        text(origins[i]+span/2,102 if mobile else 80,name,15 if mobile else 18,colors[i],700,"middle")
    for idx,(group, scale, px, size, en, cn) in enumerate(sizes):
        top = (118+idx*194) if mobile else (96+idx*160)
        rule(top)
        label = f"{scale}   {cn if zh else en}"
        text(pad,top+27,label,18 if mobile else 20,"#ffcb87" if idx==2 else white,700)
        dims = tr(f"~{px} px text",f"文字约 {px} px")
        text(width-pad,top+27, dims if mobile or paired else f"{dims}     ·     {size} px",
             15 if mobile else 17,muted,500,"end")
        for row_idx,engine in enumerate(("paddle","windows","tess")):
            row = groups[group][2][engine]
            y = top + (60+row_idx*50 if mobile else 55+row_idx*38)
            text(pad,y+6,ENGINES[engine],16 if mobile else 18,COLORS[engine],700)
            for col,field in enumerate(series):
                value = accuracy(row[field],total)
                x = origins[col]
                text(x+span/2,y,f"{value:.3%}" if paired else f"{value:.2%}",16 if mobile else 18,colors[col],700,"middle")
                length = span*value
                svg.append(f'<rect x="{x}" y="{y+6}" width="{span}" height="8" rx="2" fill="#35465e"/>')
                svg.append(f'<rect id="{group}-{engine}-{field}" x="{x}" y="{y+6}" width="{length:.6f}" '
                           f'height="8" rx="{min(2,length/2):.4f}" fill="{colors[col]}"/>')
    if paired:
        footnotes = [
            tr("Full bar = 100% on letters and digits.", "满格代表英数字符正确率 100%，忽略大小写。"),
            tr("Single = auto image + review, no retries.", "单引擎包含自动选图与复核，不重读。"),
            tr("+ Paddle uses local line retries. Tight crops.", "重读使用本地 Paddle 行模型。样本为紧裁截图。")]
        rule(700 if mobile else 576)
        for i, note in enumerate(footnotes):
            text(pad,(724 if mobile else 603)+i*23,note,15 if mobile else 17,muted if i else white)
    elif mobile:
        rule(700)
        text(pad,724,tr("Full bar = 100% accuracy on letters and digits.","满格代表 100% 正确率，只计英文字母和数字。"),15,white)
        text(pad,747,tr("Both versions use the Skill and Paddle retries.","两版均使用 Skill 和 Paddle 局部重读。"),15,muted)
        text(pad,770,tr("Windows and Tesseract.js use a second engine.","Windows 和 Tesseract.js 重读时引入第二个引擎。"),15,muted)
    else:
        rule(576)
        text(pad,603,tr("Full bar = 100% character accuracy. Only letters and digits count. Case is ignored.",
                        "满格代表 100% 字符正确率。只计英文字母和数字，忽略大小写。"),17,white)
        text(pad,628,tr("Both versions use the Skill and local Paddle retries. Windows and Tesseract.js use a second engine.",
                        "两版均使用 Skill 和 Paddle 局部重读。Windows 和 Tesseract.js 在重读时引入第二个引擎。"),17,muted)
        text(pad,651,tr("No prior enlargement or optional language model. Text height is estimated from visible ink.",
                        "未预先放大，未启用可选英文模型。文字高度按可见笔画估算，尺寸为段落截图的宽高范围。"),16,muted)
    return "\n".join(svg+["</g>","</svg>",""])



def chart_block(data, zh):
    lang="zh-CN" if zh else "en"
    base=f"benchmarks/ocr-{lang}"
    alt=escape(chart_copy(data,zh),quote=True)
    return "\n".join([CHART_START, "<picture>",
        f'  <source media="(max-width: 600px)" srcset="{base}-mobile.svg">',
        f'  <img src="{base}.svg" width="100%" alt="{alt}">',
        "</picture>", CHART_END])


# The model study and the release regression set have different denominators.
STUDY_SIZES = (("100","14–16"), ("75","12"), ("50","6–8"))
STUDY_ENGINES = (
    ("paddle", "PP-OCRv5", "hybrid"),
    ("windows", "Windows OCR", "hybrid"),
    ("tess", "Tesseract.js", "hybrid"),
    ("vl", "PaddleOCR-VL-1.8", "text"),
    ("glm", "GLM-OCR", "text"),
    ("qwen", "Qwen3-VL-2B", "text"),
)


def validate_study(data):
    keys = {k+"_"+m for k, _, last in STUDY_ENGINES for m in ("raw","zoom",last)}
    keys.update(("paddle_hybrid_joint", "glm_auto_joint"))
    for group, size, n, strict in (("local50",50,14027,14783), ("shared4",4,1173,1237)):
        if group == "shared4":
            keys.add("gemini")
        scales = data["groups"][group]
        require(set(scales) == {s for s,_ in STUDY_SIZES}, "Missing model study scale")
        for block in scales.values():
            require((block["images"],block["letters_digits"],block["nonspace"]) ==
                    (size,n,strict), "Mixed model study cohorts")
            require(set(block["runs"]) == keys, "Unexpected model study configuration")
            for row in block["runs"].values():
                require(all(type(row[k]) is int and row[k] >= 0 for k in
                            ("edits","edits_strict","exact","exact_strict","capped")),
                        "Invalid model study counts")
                require(row["capped"] <= size and row["exact_strict"] <= row["exact"] <= size,
                        "Invalid image count")
                for suffix in ("","_strict"):
                    require((row["edits"+suffix] == 0) == (row["exact"+suffix] == size),
                            "Exact count conflicts with edit distance")


def study_value(block, mode):
    return accuracy(block["runs"][mode]["edits"],block["letters_digits"])


def study_alt(data, zh):
    local, shared = (data["groups"][k] for k in ("local50","shared4"))
    desc = ("50 段英文。各行依次为原生、固定放大两倍加白边、自动处理与复核的英数字符正确率。"
            if zh else "50 English passages. Alphanumeric accuracy for raw, fixed 2× plus padding and automatic review.")
    for s,_ in STUDY_SIZES:
        desc += f" {s}% · "
        for k,name,last in STUDY_ENGINES:
            scores = [study_value(local[s],k+"_"+m) for m in ("raw","zoom",last)]
            desc += name+" "+" / ".join(f"{v:.3%}" for v in scores)+". "
    desc += ("Gemini Neon 仅测其中 4 段，三档分别为 " if zh else "Gemini Neon on 4 passages only, by scale: ")
    return desc+" / ".join(f"{study_value(shared[s],'gemini'):.3%}" for s,_ in STUDY_SIZES)


def model_svg(data, zh, mobile):
    """Keep every accuracy track linear, including very short or saturated bars."""
    def tr(en, cn):
        return cn if zh else en
    w = 496 if mobile else 1000
    pad = 16 if mobile else 30
    step = 237 if mobile else 209
    top = 117 if mobile else 109
    dy = 32 if mobile else 28
    bottom = top+step*3
    h = bottom+(248 if mobile else 190)
    x0 = 168 if mobile else 248
    gap = 12 if mobile else 28
    bar = (w-pad-x0-2*gap)/3
    colors = ("#b9cde4","#b9b2ff","#5ce5c5")
    muted = "#c4d3e5"
    gold = "#ffd391"
    title = tr("English OCR accuracy","英文 OCR 正确率")
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="title desc">',
           f'<title id="title">{title}</title><desc id="desc">{escape(study_alt(data,zh))}</desc>',
           '<defs><linearGradient id="bg" x2="0.9" y2="1"><stop stop-color="#142c45"/><stop offset="1" stop-color="#0d182b"/></linearGradient></defs>',
           f'<rect width="{w}" height="{h}" rx="18" fill="url(#bg)"/>',
           '<g font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" style="font-variant-numeric:tabular-nums">']

    def txt(x,y,s,size=16,color="#f8fbff",weight=400,align="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{align}">{escape(s)}</text>')

    def rule(y):
        svg.append(f'<path d="M{pad} {y}H{w-pad}" stroke="#385069"/>')

    txt(pad,37,title,23 if mobile else 28,weight=700)
    txt(w-pad,35,tr("EXPERIMENT","独立实验"),14 if mobile else 16,gold,700,"end")
    txt(pad,63,tr("50 passages · 14,027 letters and digits per scale","同一批 50 段英文 · 每档 14,027 个英数字符"),16 if mobile else 18,muted)
    if not mobile:
        txt(w-pad,63,data["date"],16,muted,400,"end")
    heads = (tr("Raw OCR","原生"),tr("Fixed 2×","固定 2×"),tr("Auto¹","自动复核¹"))
    txt(pad,top-12,tr("Local engine","本地引擎"),16,muted,700)
    for col, head in enumerate(heads):
        txt(x0+col*(bar+gap)+bar/2,top-12,head,16 if mobile else 18,colors[col],700,"middle")
    for idx,(s,px) in enumerate(STUDY_SIZES):
        y = top + idx*step
        rule(y)
        label = (tr("Original","原尺寸"),tr("Medium","中等尺寸"),tr("Tiny text","小字压力测试"))[idx]
        txt(pad,y+24,f"{s}%   {label}",18 if mobile else 19,gold if idx==2 else "#ffffff",700)
        txt(w-pad,y+24,tr(f"Text ~{px} px",f"字高约 {px} px"),16,muted,400,"end")
        block=data["groups"]["local50"][s]
        for row,(k,name,last) in enumerate(STUDY_ENGINES):
            line=y+48+row*dy
            txt(pad,line+4,name,15 if mobile else 17,COLORS[k],700)
            for col,mode in enumerate(("raw","zoom",last)):
                key=k+"_"+mode
                v=study_value(block,key)
                x=x0+col*(bar+gap)
                star="*" if block["runs"][key]["edits"]>block["letters_digits"] else ""
                txt(x+bar/2,line,f"{v:.3%}"+star,16 if mobile else 17,colors[col],700,"middle")
                svg.append(f'<rect x="{x}" y="{line+4}" width="{bar}" height="6" rx="2" fill="#364a62"/>')
                svg.append(f'<rect id="s{s}-{key}" x="{x}" y="{line+4}" width="{v*bar:.6f}" height="6" rx="2" fill="{colors[col]}"/>')
    # The cloud subset has its own visual boundary and explicit denominator.
    svg.append(f'<rect x="{pad-6}" y="{bottom}" width="{w-2*pad+12}" height="{88 if mobile else 76}" rx="10" fill="#203751"/>')
    txt(pad+6,bottom+25,tr("Gemini Neon · web","Gemini Neon · 网页版"),17,COLORS["gemini"],700)
    txt(w-pad-6,bottom+25,tr("4 passages only","仅测其中 4 段"),16,gold,700,"end")
    for i,(s,_) in enumerate(STUDY_SIZES):
        v=study_value(data["groups"]["shared4"][s],"gemini")
        x=pad+(w-2*pad)*(i+.5)/3
        if mobile:
            txt(x,bottom+49,s+"%",14,muted,500,"middle")
            txt(x,bottom+72,f"{v:.3%}",17,colors[2],700,"middle")
        else:
            txt(x,bottom+56,f"{s}%   ·   {v:.3%}",18,colors[2],700,"middle")
    if mobile:
        lines=tr(["Full bar = 100% · letters and digits, case ignored.",
                  "Fixed 2× adds a 32 px white border on all sides.",
                  "¹ Preview auto mode includes Paddle line retries",
                  "for the first three rows. The others use text review.",
                  "* Repeated text pushed error above 100%.",
                  "Gemini used a smaller sample. See study notes."],
                 ["满格为 100%。只计英数字符，忽略大小写。",
                  "固定 2× 放大后，四周各加 32 像素白边。",
                  "¹ 预览版自动复核允许前三行使用 Paddle 局部重读。",
                  "后三行使用自动选图和文字校对，不重读。",
                  "* 重复输出使错误率超过 100%，正确率显示为 0%。",
                  "Gemini 仅测 4 段，不能与其余 50 段直接排名。"])
    else:
        lines=tr(["Full bar = 100% accuracy on letters and digits, ignoring case. Fixed 2× includes a 32 px white border.",
                  "¹ Auto uses preview image selection. The first three rows allow Paddle line retries. The last three use text review.",
                  "* Repeated output pushed error above 100%. The chart floors accuracy at zero.",
                  "Gemini used a smaller sample. This experiment includes models outside the published package."],
                 ["满格为 100% 正确率。只计英数字符，忽略大小写。固定 2× 放大后四周各加 32 像素白边。",
                  "¹ 预览版自动选图后，前三行允许使用 Paddle 局部重读，后三行只做文字校对。",
                  "* 重复输出使错误率超过 100%，正确率按 0% 显示。",
                  "Gemini 仅测 4 段，不能与其余 50 段直接排名。部分实验模型尚未接入公开版。"])
    for i,line in enumerate(lines):
        txt(pad,bottom+(114 if mobile else 103)+i*23,line,15 if mobile else 16,muted)
    return "\n".join(svg+["</g>","</svg>",""])


def model_block(data, zh):
    base = "benchmarks/models-"+("zh-CN" if zh else "en")
    link = ("[实验方法、七种方案的同图对照和限制](benchmarks/model-study.md) · 部分模型仅供实验，未集成到公开版。"
            if zh else "[Methods, matched results and limitations](benchmarks/model-study.md) · Some models are experimental and not bundled with the release.")
    return "\n".join([CHART_START, "<picture>",
        f'  <source media="(max-width: 600px)" srcset="{base}-mobile.svg">',
        f'  <img src="{base}.svg" width="100%" alt="{escape(study_alt(data,zh),quote=True)}">',
        "</picture>", "", link, CHART_END])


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
           tr(f"**{version}** · The same {count} passages from the Python 3.13 docs at three render scales. Each group has {n:,} reference letters and digits. Higher is better.",
              f"**{version}** · Python 3.13 官方文档的同一批 {count} 段英文正文，分别渲染三档尺寸。每组 {n:,} 个参考字符，只计字母和数字。正确率越高越好。"),"",
           tr("| Render | Approx. ink height | Crop width × height (px) | Same line at each scale |",
              "| 渲染比例 | 笔画高度约 | 截图宽 × 高（像素） | 同一行文字的实测大小 |"),
           "| --- | ---: | --- | --- |"]
    for group,scale,px,size,en,cn in SIZES:
        lines.append(f"| {scale} · {tr(en,cn)} | {px} px | {size} | ![{scale}](benchmarks/sample-{scale[:-1]}.png) |")
    lines.extend(["",tr("Source snippets from the [Python tutorial](https://docs.python.org/3.13/tutorial/classes.html), © Python Software Foundation. [License](https://docs.python.org/3.13/license.html). Display size depends on your screen.",
                        "截图节选自 [Python 教程](https://docs.python.org/3.13/tutorial/classes.html)的英文原文，© Python Software Foundation。[许可说明](https://docs.python.org/3.13/license.html)。实际显示大小取决于屏幕。"),""])
    for group,scale,px,size,en,cn in SIZES:
        count,n,runs=results[group]
        lines.extend([f"### {scale} · {tr(en,cn)}", "",
            tr("| First pass | Raw OCR | + Skill only | + Paddle retries | + English model | Gain¹ |",
               "| 首次识别 | 原生 OCR | 仅加 Skill | 再加 Paddle 重读 | 再加英文模型 | 正确率变化¹ |"),
            "| --- | ---: | ---: | ---: | ---: | ---: |"])
        for e,label in ENGINES.items():
            r=runs[e]
            cells=[f"{accuracy(r[k],n):.2%}" for k in ("raw","current_only","current_retry","model_retry")]
            lines.append("| "+" | ".join([label,*cells,gain(r["raw"],r["current_retry"],n,zh)])+" |")
        lines.extend(["",tr("Best on this group — ","本组最佳为 ")+winner(group)+tr(".","。"),""])
    lines.extend([tr("¹ Each step adds to the last. Gain compares Skill + Paddle retries with raw OCR, in percentage points. The optional model is excluded. Windows and Tesseract.js use a second engine for retries.",
                     "¹ 变化按未舍入的正确率计算，比较加 Paddle 重读后与原生 OCR 的差值，不含可选模型。Windows 和 Tesseract.js 在重读时引入了第二个引擎。"),"",
                  tr("**Why the drop at 50%?** Windows returned only 211 letters and digits for 6,852 reference characters, including two empty readings. This tiny-text stress test does not represent normal desktop use.",
                     "**为什么 50% 时 Windows 只有 3.02%？** 6,852 个参考字符中，原生引擎总共只输出了 211 个字母和数字，两张图完全没有输出。这是小字漏读压力测试，不能代表正常桌面表现。"),"",
                  tr("Best after enlarging the 50% inputs 2× with 32 px of white padding — ",
                     "把同一批 50% 小图放大两倍并加 32 像素白边后，最佳为 ")+winner("prose-resized")+tr(".","。"),"",
                  tr("The benchmark runs the Python pipeline shared by the Skill and library, with no manual fixes or prior feedback. [Method and update guide](benchmarks/README.md).",
                     "实测运行 Skill 与 Python 库共用的校对流程，不加人工改字或历史反馈。[测试方法与更新说明](benchmarks/README.md)。"),"",
                  "<details><summary>"+tr("Original size, enlarged images, code and previous version",
                      "展开查看原尺寸、放大输入、代码和上一版对照")+"</summary>","",
                  tr("Counts are character edits. Both versions can call the same Paddle line model. Better and worse count images compared with raw OCR.",
                     "数字为字符编辑数。两版均可调用同一 Paddle 行模型。改善和退化按新版加重读相对原生 OCR 的逐图净变化统计。"),"",
                  tr(f"| Input | Engine | Raw | Skill only | {prev} + retries | {version} + retries | Better / worse |",
                     f"| 输入 | 引擎 | 原生 | 仅加 Skill | {prev} 加重读 | {version} 加重读 | 改善 / 退化 |"),
                  "| --- | --- | ---: | ---: | ---: | ---: | ---: |"])
    labels=[tr("Prose 100%","正文 100%"),tr("Prose 75%","正文 75%"),tr("Prose 50%","正文 50%"),tr("Prose 50% enlarged","正文 50% 再放大"),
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


def shared_table(study):
    rows=["| Raw / 原图 | 100% | 75% | 50% |", "| --- | ---: | ---: | ---: |"]
    engines=[(key+"_raw",label) for key,label,_ in STUDY_ENGINES]
    for key,label in engines+[("gemini","Gemini Neon")]:
        values=[study["groups"]["shared4"][s]["runs"][key] for s,_ in STUDY_SIZES]
        cells=[f"{v['edits']} / {v['edits_strict']}" for v in values]
        rows.append("| "+" | ".join([label,*cells])+" |")
    return "\n".join(rows)


def update(check=False):
    data=json.loads((ROOT/"benchmarks/english.json").read_text("utf8"))
    paired=json.loads((ROOT/"benchmarks/three-scales.json").read_text("utf8"))
    vision=runpy.run_path(str(ROOT/"benchmarks/vision_chart.py"))
    current=json.loads((ROOT/"benchmarks/vision-500.json").read_text("utf8"))
    scores=vision["summarize"](current,paired)
    routing = runpy.run_path(str(ROOT/"benchmarks/router_chart.py"))
    routed = json.loads((ROOT/"benchmarks/routing-500.json").read_text("utf8"))
    routing_scores = routing["summarize"](routed,current)
    combined = vision["with_routes"](scores, routing_scores)
    study=json.loads((ROOT/"benchmarks/model-study.json").read_text("utf8"))
    validate_study(study)
    review = json.loads((ROOT/"benchmarks/review-500.json").read_text("utf8"))
    notices = routing["review_counts"](review,routed)
    holdout = runpy.run_path(str(ROOT/"benchmarks/independent.py"))
    trial = json.loads((ROOT/"benchmarks/independent.json").read_text("utf8"))
    scores24 = holdout["aggregate"](trial)
    compare = runpy.run_path(str(ROOT/"benchmarks/six34.py"))
    six = json.loads((ROOT/"benchmarks/six34.json").read_bytes())
    matched = compare["aggregate"](trial,six)
    all41 = runpy.run_path(str(ROOT/"benchmarks/six41.py"))
    six_live = all41["validate"](json.loads((ROOT/"benchmarks/six41.json").read_bytes()))
    study100 = runpy.run_path(str(ROOT/"benchmarks/six100.py"))
    six100 = study100["load"](ROOT/"benchmarks/six100.csv", all41["NAMES"])
    study41 = runpy.run_path(str(ROOT/"benchmarks/prose41.py"))
    prose = study41["validate"](json.loads((ROOT/"benchmarks/prose41.json").read_bytes()))
    study40 = runpy.run_path(str(ROOT/"benchmarks/clean40.py"))
    clean = study40["validate"](json.loads((ROOT/"benchmarks/clean40.json").read_bytes()))
    study39 = runpy.run_path(str(ROOT/"benchmarks/validation39.py"))
    validation = study39["validate"](json.loads((ROOT/"benchmarks/validation39.json").read_bytes()))
    study38 = runpy.run_path(str(ROOT/"benchmarks/order38.py"))
    order = study38["validate"](json.loads((ROOT/"benchmarks/order38.json").read_bytes()))
    study37 = runpy.run_path(str(ROOT/"benchmarks/select37.py"))
    select = study37["validate"](json.loads((ROOT/"benchmarks/select37.json").read_bytes()))
    study36 = runpy.run_path(str(ROOT/"benchmarks/mixed36.py"))
    mixed = study36["validate"](json.loads((ROOT/"benchmarks/mixed36.json").read_bytes()))
    study35 = runpy.run_path(str(ROOT/"benchmarks/auto35.py"))
    adaptive = study35["validate"](json.loads((ROOT/"benchmarks/auto35.json").read_bytes()))
    front = runpy.run_path(str(ROOT/"benchmarks/overview33.py"))
    study33 = runpy.run_path(str(ROOT/"benchmarks/summary33.py"))
    cross = study33["validate"](json.loads((ROOT/"benchmarks/cross33.json").read_bytes()))
    study32 = runpy.run_path(str(ROOT/"benchmarks/values32.py"))
    values = study32["validate"](json.loads((ROOT/"benchmarks/values32.json").read_bytes()))
    study31 = runpy.run_path(str(ROOT/"benchmarks/schedule31.py"))
    schedule = study31["validate"](json.loads((ROOT/"benchmarks/schedule31.json").read_bytes()))
    overview = front["aggregate"](trial,schedule,values)
    study30 = runpy.run_path(str(ROOT/"benchmarks/cells30.py"))
    cells = study30["validate"](json.loads((ROOT/"benchmarks/cells30.json").read_bytes()))
    study29 = runpy.run_path(str(ROOT/"benchmarks/field29.py"))
    field = study29["validate"](json.loads((ROOT/"benchmarks/field29.json").read_bytes()))
    study28 = runpy.run_path(str(ROOT/"benchmarks/queue28.py"))
    budget = study28["validate"](json.loads((ROOT/"benchmarks/queue28.json").read_bytes()))
    study27 = runpy.run_path(str(ROOT/"benchmarks/precision27.py"))
    risk = study27["validate"](json.loads((ROOT/"benchmarks/precision27.json").read_bytes()))
    study26 = runpy.run_path(str(ROOT/"benchmarks/transfer26.py"))
    panels = study26["validate"](json.loads((ROOT/"benchmarks/transfer26.json").read_bytes()))
    study25 = runpy.run_path(str(ROOT/"benchmarks/learning.py"))
    replay = study25["validate"](json.loads((ROOT/"benchmarks/learning.json").read_text("utf8")))
    package=(ROOT/"pyproject.toml").read_text("utf8")
    match=re.search(r'^version = "([^"]+)"',package,re.M)
    require(match and prose["version"]==six_live["version"]=="0.41.0a1", "Check package and historical measurement versions")
    current_version = match.group(1)
    skill_dir = ROOT/"skills/ocr-context-corrector"
    require(f'__version__ = "{current_version}"' in (skill_dir/"scripts/adaptive_ocr/__init__.py").read_text("utf8")
            and f'version: "{current_version}"' in (skill_dir/"SKILL.md").read_text("utf8"),
            "Keep the package, Python library and Skill on the same version")
    notes=ROOT/"benchmarks/model-study.md"
    head,tail=notes.read_text("utf8").split("<!-- shared:start -->")
    _,end=tail.split("<!-- shared:end -->")
    changes={ROOT/"benchmarks/results.md":details(data),
             notes:head+"<!-- shared:start -->\n\n"+shared_table(study)+"\n\n<!-- shared:end -->"+end}
    for file,zh in [("README.md",False),("README.zh-CN.md",True)]:
        path=ROOT/file
        text=path.read_text("utf8")
        require(text.startswith(CHART_START) and text.count(CHART_START)==text.count(CHART_END)==1,
                "The chart must be the first README block")
        header = vision["headline"](combined,zh,routed=True,prior=scores)
        note = ("**0.23.0a1** · 识别文本与 0.22 相同，准确模式需要人工检查的图片从 "
                f"{notices['accurate'][0]} 张降至 {notices['accurate'][1]} 张。"
                if zh else f"**0.23.0a1** · Same readings as 0.22. Accurate flagged {notices['accurate'][1]} images instead of {notices['accurate'][0]} for manual review.")
        header = header.replace(CHART_END, "\n"+note+"\n"+CHART_END)
        past_header = header.splitlines()[1:-1]
        earlier=holdout["header"](trial,scores24,zh).splitlines()[1:-1]
        text=study100["header"](six100,zh,current_version)+text[text.index(CHART_END)+len(CHART_END):]
        for mobile in (False, True):
            tag = "zh-CN" if zh else "en"
            filename = f"ocr-{tag}" + ("-mobile" if mobile else "") + ".svg"
            changes[ROOT/"benchmarks"/filename] = chart_svg(paired,zh,mobile)
            study_name = filename.replace("ocr-", "models-")
            changes[ROOT/"benchmarks"/study_name] = model_svg(study, zh, mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "transfer26-")]=study26["chart"](panels,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "precision27-")]=study27["chart"](risk,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "queue28-")]=study28["chart"](budget,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "field29-")]=study29["chart"](field,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "cells30-")]=study30["chart"](cells,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "schedule31-")]=study31["chart"](schedule,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "values32-")]=study32["chart"](values,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "overview33-")]=front["chart"](overview,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "six34-")]=compare["chart"](matched,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "auto35-")]=study35["chart"](adaptive,matched,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "mixed36-")]=study36["chart"](mixed,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "select37-")]=study37["chart"](select,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "order38-")]=study38["chart"](order,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "validation39-")]=study39["chart"](validation,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "clean40-")]=study40["chart"](clean,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "prose41-")]=study41["chart"](prose,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "six41-")]=all41["chart"](six_live,zh,mobile)
            changes[ROOT/"benchmarks"/filename.replace("ocr-", "six100-")]=study100["chart"](six100,zh,mobile,all41["chart"])
            learning_name=filename.replace("ocr-", "learning-")
            changes[ROOT/"benchmarks"/learning_name]=study25["chart"](replay,zh,mobile)
            trial_name = filename.replace("ocr-", "independent-")
            changes[ROOT/"benchmarks"/trial_name] = holdout["svg"](trial,scores24,zh,mobile)
            featured = filename.replace("ocr-", "engines-")
            changes[ROOT/"benchmarks"/featured] = vision["svg"](combined,review["version"],zh,mobile,routed=True)
            router_name = filename.replace("ocr-", "routing-")
            changes[ROOT/"benchmarks"/router_name] = routing["graphic"](routing_scores,routed["version"],zh,mobile)
            current_name = filename.replace("ocr-", "vision-")
            changes[ROOT/"benchmarks"/current_name] = vision["svg"](scores,current["version"],zh,mobile)
        require(text.count(START)==text.count(END)==1 and text.index(START)<text.index(END),
                "Benchmark markers missing or duplicated")
        prior = paired_table(paired,zh).splitlines()[2:-1]
        heading,body = vision["table"](current,scores,zh).split("\n",1)
        previous = vision["headline"](scores,zh).splitlines()[1:-3]
        title = "上一版 · 0.21.0a1" if zh else "Previous release · 0.21.0a1"
        checklist = routing["review_table"](notices,zh)
        modes = routing["block"](routing_scores,zh).splitlines()[1:-1]
        subtitle = "0.22 · 复核模式与格式清理" if zh else "0.22 · Routing and formatting"
        history = "0.23 · 旧回归集" if zh else "0.23 · Earlier regression set"
        intro = "\n".join([heading,"",study100["summary"](six100,zh),"",all41["summary"](six_live,zh),"",("#### 0.41 早期专项测试" if zh else "#### Earlier 0.41 study"),"",*study41["header"](prose,zh).splitlines()[1:-1],"",study41["summary"](prose,zh),"",*study40["header"](clean,zh).splitlines()[1:-1],"",study40["summary"](clean,zh),"",*study39["header"](validation,zh).splitlines()[1:-1],"",study39["summary"](validation,zh),"",*study38["header"](order,zh).splitlines()[1:-1],"",study38["summary"](order,zh),"",*study37["header"](select,zh).splitlines()[1:-1],"",study37["summary"](select,zh),"",*study36["header"](mixed,zh).splitlines()[1:-1],"",study36["summary"](mixed,zh),"",*study35["header"](adaptive,zh).splitlines()[1:-1],"",study35["summary"](adaptive,zh),"",*compare["header"](matched,zh).splitlines()[1:-1],"",compare["summary"](matched,zh),"",study33["summary"](cross,zh),"",*study32["header"](values,zh).splitlines()[1:-1],"",study32["summary"](values,zh),"",*study31["header"](schedule,zh).splitlines()[1:-1],"",study31["summary"](schedule,zh),"",*study30["header"](cells,zh).splitlines()[1:-1],"",study30["summary"](cells,zh),"",*study29["header"](field,zh).splitlines()[1:-1],"",study29["summary"](field,zh),"",*study28["header"](budget,zh).splitlines()[1:-1],"",study28["summary"](budget,zh),"",*study27["header"](risk,zh).splitlines()[1:-1],"",study27["summary"](risk,zh),"",*study26["header"](panels,zh).splitlines()[1:-1],"",study26["summary"](panels,zh),"",*study25["header"](replay,zh).splitlines()[1:-1],"",study25["summary"](replay,zh),"",*earlier,"",holdout["table"](scores24,zh).split("\n",1)[1],"","### "+history,"",*past_header,"",checklist, "", "### "+subtitle, "", *modes, "", "### "+title, "", *previous, body])
        label = "早期实验 · 50 段与 Gemini 小样本" if zh else "Pilot · 50 passages and a separate Gemini subset"
        archive = model_block(study,zh).splitlines()[1:-3]
        section = "\n".join([START,intro,*prior,"<details>",f"<summary>{label}</summary>","",
                              *archive,"","[Method / 实验方法](benchmarks/model-study.md)","","</details>",END])
        changes[path]=text[:text.index(START)]+section+text[text.index(END)+len(END):]
    for path,new in changes.items():
        if not path.exists() or new!=path.read_text("utf8"):
            require(not check, f"Stale {path.name}. Run python benchmarks/render.py")
            path.write_bytes(new.encode("utf8"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    update(parser.parse_args().check)
