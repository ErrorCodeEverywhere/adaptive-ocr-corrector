"""Bilingual 0.21 preview figures. Read edit counts only, never source text."""
from html import escape
import json
from pathlib import Path
import re

COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_text("utf8"))


SCALES = (("100", "14–16"), ("75", "12"), ("50", "6–8"))
NEW = {"glm": "GLM-OCR", "qwen": "Qwen3-VL-2B", "vl": "PaddleOCR-VL-1.8"}
OLD = {"paddle": "PP-OCRv5", "windows": "Windows OCR", "tess": "Tesseract.js"}
FIELDS = ["raw", "prepared", "auto", "raw_strict", "auto_strict", "raw_caps", "auto_caps"]


def validate(data, old):
    """Bind each record to the exact prior crop and validate all edit columns."""
    if data["fields"] != FIELDS or data["baseline"] != old["version"]:
        raise ValueError("Unexpected vision schema or baseline")
    if set(data["scales"]) != {s for s,_ in SCALES}:
        raise ValueError("Missing vision scale")
    if not re.fullmatch(r"[0-9][a-zA-Z0-9.+-]{0,16}", data["version"]):
        raise ValueError("Invalid version")
    for scale, rows in data["scales"].items():
        prior = old["scales"][scale]
        if len(rows) != 500 or set(rows) != set(prior):
            raise ValueError("Vision sample differs from the release sample")
        for ident, row in rows.items():
            original = prior[ident]
            if (row["sha"] != original["sha"] or row["n"] != original["n"]
                    or type(row["n_strict"]) is not int or row["n_strict"] <= 0
                    or set(row["engines"]) != set(NEW)):
                raise ValueError("Unpaired vision record")
            for key, values in row["engines"].items():
                if (len(values) != len(FIELDS) or any(type(n) is not int or n < 0 for n in values)
                        or max(values[-2:]) > 1):
                    raise ValueError("Bad vision score")
                if key == "vl" and values[0] != values[1]:
                    raise ValueError("The original-size profile must preserve the first pass")


def summarize(data, old):
    validate(data, old)
    out = {}
    for s,_ in SCALES:
        prior = old["scales"][s]
        rows = data["scales"][s]
        n = sum(x["n"] for x in rows.values())
        if n != 139858:
            raise ValueError("Unexpected character total")
        out[s] = {}
        for key in (*OLD, *NEW):
            if key in NEW:
                readings = [x["engines"][key] for x in rows.values()]
                raw = [x[0] for x in readings]
                current = [x[2] for x in readings]
            else:
                readings = [x["engines"][key] for x in prior.values()]
                raw = [x[old["fields"].index("raw")] for x in readings]
                current = [x[old["fields"].index("hybrid")] for x in readings]
            out[s][key] = dict(raw=max(0,1-sum(raw)/n), final=max(0,1-sum(current)/n),
                               edits=sum(current), exact=current.count(0), overflow=sum(raw)>n)
    return out


def totals(scores):
    return {key:sum(scores[scale][key]["edits"] for scale,_ in SCALES)
            for key in ("paddle", *NEW)}


def edit_change(edits, baseline, zh):
    if not baseline:
        return "—"
    if edits == baseline:
        return "持平" if zh else "No change"
    return f"{(edits-baseline)/baseline:+.2%}".replace("-", "−")


def alt(scores, zh):
    desc = ("500 段英文。原生及增强后的英数字符正确率，末列为英数全对段数。"
            if zh else "500 passages. Raw and reviewed alphanumeric accuracy, followed by exact passage counts. Lower edit totals are better.")
    for s,_ in SCALES:
        desc += f" {s}%"
        for k,name in {**OLD, **NEW}.items():
            v = scores[s][k]
            desc += f" · {name} {v['raw']:.3%} / {v['final']:.3%} / {v['exact']}"
    counts = totals(scores)
    desc += " 三档字符错误总数（越少越好）" if zh else " Total edits"
    for k,name in {"paddle":"0.20 PP-OCRv5",**NEW}.items():
        desc += f" · {name} {counts[k]:,}"
    return desc


def with_routes(scores, routes):
    """Use the matching 0.22 previews. Never mutate the archived 0.21 chart."""
    combined = {}
    for scale, rows in scores.items():
        combined[scale] = dict(rows)
        for engine, mode in (("glm", "accurate"), ("vl", "vl22")):
            r = routes[scale][mode]
            if r["before"] != rows[engine]["edits"]:
                raise ValueError("Mismatched route baseline")
            combined[scale][engine] = dict(rows[engine], final=r["new"],
                                            edits=r["edits"], exact=r["exact"])
    return combined


def svg(scores, version, zh, mobile, *, routed=False):
    def tr(en,cn):
        return cn if zh else en
    w,h = (500,1208) if mobile else (1000,1006)
    pad = 16 if mobile else 30
    top,step = (300,244) if mobile else (224,218)
    span = 98 if mobile else 213
    cols = (170,281) if mobile else (220,470)
    right = 441 if mobile else 911
    pale,mint,gold = "#c4d6ee","#62edce","#ffd087"
    title = tr("English OCR accuracy","英文 OCR 正确率")
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
         f'<title id="title">{title} · {escape(version)}</title><desc id="desc">{escape(alt(scores,zh))}</desc>',
         '<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#142d46"/><stop offset="1" stop-color="#0d182b"/></linearGradient></defs>',
         f'<rect width="{w}" height="{h}" rx="18" fill="url(#bg)"/>',
         '<g font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" style="font-variant-numeric:tabular-nums">']

    def text(x,y,label,size=16,color="#f8fbff",weight=400,anchor="start"):
        s.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(label)}</text>')

    def rule(y):
        s.append(f'<path d="M{pad} {y}H{w-pad}" stroke="#405777"/>')

    text(pad,36,title,23 if mobile else 27,weight=700)
    text(w-pad,35,"v"+version+" "+tr("PREVIEW","预览版"),15 if mobile else 17,gold,600,"end")
    text(pad,63,tr("500 passages · 139,858 letters and digits per scale",
                   "同一批 500 段英文 · 每档 139,858 个英数字符"),16 if mobile else 18,pale)
    # Counts span the same three scales. Changes here are relative edit counts,
    # while the main bars below always use a 0–100% character accuracy scale.
    counts = totals(scores)
    baseline = counts["paddle"]
    text(pad,91,tr("Total character errors vs 0.20 · lower is better",
                   "三档字符错误总数（越少越好）· 较 0.20 的变化"),16 if mobile else 18,gold,600)
    names = {"paddle":"0.20 · PP-OCRv5","glm":"GLM-OCR",
             "qwen":"Qwen3-VL-2B","vl":"PaddleOCR-VL-1.8"}
    if routed:
        names["glm"] = tr("GLM-OCR + Accurate", "GLM-OCR · 准确模式")
    gap = 8 if mobile else 12
    ncols = 2 if mobile else 4
    width = (w - 2*pad - gap*(ncols-1))/ncols
    for idx,(key,name) in enumerate(names.items()):
        x = pad + (idx%ncols)*(width + gap)
        y = 103 + (idx//ncols)*76
        edits = counts[key]
        color = mint if edits < baseline else ("#ffb49d" if edits > baseline else pale)
        label = tr("baseline","基准") if not idx else edit_change(edits,baseline,zh)
        s.append(f'<rect x="{x}" y="{y}" width="{width}" height="68" rx="8" fill="#203950"/>')
        text(x+12,y+23,name,16,COLORS[key],700)
        text(x+12,y+53,f"{edits:,}",23,"#ffffff",700)
        text(x+width-12,y+52,label,16,color,700,"end")
    text(pad,top-12,tr("Engine","识别引擎"),16,pale,600)
    if not mobile:
        text(773,top-12,tr("Δ vs raw (pp)","较原生（百分点）"),16,pale,600,"middle")
    for x, label, col in zip(cols,(tr("Raw","原生"),tr("Reviewed¹","增强后¹")),(pale,mint)):
        text(x+span/2,top-12,label,16 if mobile else 18,col,700,"middle")
    text(right,top-12,tr("Exact","全对段数"),16,gold,700,"middle")
    for i,(scale,px) in enumerate(SCALES):
        y=top+step*i
        rule(y)
        label=(tr("Original","原尺寸"),tr("Medium","中等尺寸"),tr("Tiny text","小字压力测试"))[i]
        text(pad,y+24,scale+"%  "+label,18 if mobile else 20,gold if i==2 else "#ffffff",700)
        text(w-pad,y+24,tr(f"Text ~{px} px",f"字高约 {px} px"),16,pale,400,"end")
        for j,(key,name) in enumerate({**OLD,**NEW}.items()):
            if routed and key == "glm" and not mobile:
                name = tr("GLM-OCR + Accurate","GLM-OCR · 准确模式")
            v = scores[scale][key]
            yy = y + 47 + (33 if mobile else 29)*j + (6 if j>=3 else 0)
            text(pad,yy+4,name,15 if mobile else 18,COLORS[key],700)
            for x,field,col in zip(cols,("raw","final"),(pale,mint)):
                percent=v[field]
                star="*" if field=="raw" and v["overflow"] else ""
                text(x+span/2,yy,f"{percent:.3%}"+star,16 if mobile else 17,col,700,"middle")
                s.append(f'<rect x="{x}" y="{yy+4}" width="{span}" height="6" rx="2" fill="#364a62"/>')
                s.append(f'<rect id="s{scale}-{key}-{field}" x="{x}" y="{yy+4}" width="{percent*span:.6f}" height="6" rx="2" fill="{col}"/>')
            if not mobile:
                change = (v["final"] - v["raw"]) * 100
                value = "—*" if v["overflow"] else (f"{change:+.3f}" if change else "0.000")
                text(773,yy+3,value,16,mint if change and not v["overflow"] else pale,600,"middle")
            text(right,yy+3,f"{v['exact']} / 500",15 if mobile else 17,gold,600,"middle")
    end=top+step*3
    rule(end)
    if mobile:
        notes=tr(["Full bar = 100%. Exact counts use reviewed text.",
                  "Only letters and digits count. Case is ignored.",
                  "¹ First three rows use 0.20 with Paddle retries.",
                  "GLM and Qwen use 2× plus a 32 px border.",
                  "PaddleOCR-VL keeps the original size.",
                  "* Repeated text pushed errors above 100%."],
                 ["满格为 100%。末列为增强后英数全对的段数。","只计字母和数字，忽略大小写。",
                  "¹ 前三行沿用 0.20 加 Paddle 局部重读。","GLM 和 Qwen 放大两倍，四周加 32 像素白边。",
                  "PaddleOCR-VL 使用原尺寸。","* 重复输出导致错误率超过 100%，正确率按零显示。"])
    else:
        notes=tr(["Full bar = 100%. Exact counts require all letters and digits to match after review, ignoring case.",
                  "¹ First three rows use 0.20 with Paddle retries. The last three use region-level OCR and English review.",
                  "GLM and Qwen use 2× with a 32 px white border. PaddleOCR-VL uses the original size.",
                  "* Repeated text drove the raw error rate above 100%. Accuracy is shown as zero and the gain is omitted."],
                 ["满格为 100%。末列统计增强后英数字符全部正确的段数，忽略大小写、标点和空格。",
                  "¹ 前三行沿用 0.20 加 Paddle 局部重读，后三行使用视觉模型识别整段，再做英文校对。",
                  "GLM 和 Qwen 放大两倍并加 32 像素白边，PaddleOCR-VL 保持原尺寸。",
                  "* 重复输出导致原生错误率超过 100%，正确率按零显示，不列百分点变化。"])
    if routed:
        notes = list(notes)
        notes[3 if mobile else 1] = tr(
            "GLM uses Accurate cross-checks. Qwen uses 2×." if mobile else
            "¹ First three rows use 0.20 with Paddle retries. GLM uses 0.22 Accurate cross-checks. Qwen uses the 0.21 profile.",
            "GLM 启用准确模式交叉核对，Qwen 使用两倍放大。" if mobile else
            "¹ 前三行沿用 0.20 加 Paddle 重读。GLM 启用 0.22 准确模式交叉核对，Qwen 沿用 0.21 配置。")
        notes[4 if mobile else 2] = tr(
            "GLM also uses 2×. VL removes text decoration." if mobile else
            "GLM and Qwen use 2× plus a 32 px border. PaddleOCR-VL keeps the original size and cleans up text decoration.",
            "GLM 也放大两倍。VL 保持原尺寸，清理排版标记。" if mobile else
            "GLM 和 Qwen 放大两倍并加 32 像素白边。PaddleOCR-VL 保留原尺寸并清理排版标记。")
    for i,note in enumerate(notes):
        text(pad,end+24+i*24,note,15 if mobile else 16,pale)
    return "\n".join(s+["</g>","</svg>",""])


def headline(scores,zh,*,routed=False,prior=None):
    tag = "zh-CN" if zh else "en"
    link = ("[实验方法与严格评分](benchmarks/vision.md) · [Gemini 小样本对照](benchmarks/model-study.md)"
            if zh else "[Methods and strict scores](benchmarks/vision.md) · [Separate Gemini subset](benchmarks/model-study.md)")
    counts = totals(scores)
    before,after = counts["paddle"],counts["glm"]
    effect = (f"**从 0.20 的 PP-OCRv5 加重读，换到 0.21 的 GLM-OCR 加两倍放大和白边**，"
              f"三档英数字符错误总数从 {before:,} 变为 {after:,}（{edit_change(after,before,zh)}）。"
              if zh else f"**GLM-OCR with 2× enlargement and padding** vs PP-OCRv5 with retries in 0.20 · "
              f"{before:,} → {after:,} alphanumeric edits across three scales ({edit_change(after,before,zh)}).")
    prefix = "engines" if routed else "vision"
    if routed:
        effect = ("**GLM-OCR 准确模式** · 相比 0.21 的 GLM 单独识别，三档英数错误总数从 "
                  if zh else "**GLM-OCR with Accurate checks** · Total alphanumeric errors vs GLM alone in 0.21 dropped from ")
        previous = totals(prior)["glm"]
        effect += (f"{previous:,} 降至 {after:,}。图顶百分比以 0.20 的 PP-OCRv5 为基准。" if zh else
                   f"{previous:,} to {after:,}. The percentages at the top use PP-OCRv5 in 0.20 as the baseline.")
        link = ("[三种复核模式](benchmarks/routing.md) · " if zh else "[Routing modes](benchmarks/routing.md) · ") + link
    return "\n".join(["<!-- ocr-chart:start -->", "<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/{prefix}-{tag}-mobile.svg">',
        f'  <img src="benchmarks/{prefix}-{tag}.svg" width="100%" alt="{escape(alt(scores,zh),quote=True)}">',
        "</picture>", "", effect, "", link, "<!-- ocr-chart:end -->"])


def table(data, scores, zh):
    def tr(en,cn):
        return cn if zh else en
    lines=[tr("## OCR comparison","## OCR 效果对比"),"",
           tr("The baseline is PP-OCRv5 with automatic preprocessing and line retries in 0.20.0a1. Choose a new vision profile explicitly. This comparison changes both model and input processing. English spelling review did not further reduce the edit counts on these images.",
              "基准为 0.20.0a1 的 PP-OCRv5 自动选图与局部重读。新模型需要手动选择。跨版本对比同时改变了模型和输入处理方式。在这批图片上，后续英文拼写复核没有进一步减少英数编辑。"),"",
           tr("| Scale | Profile | Raw | Reviewed | Δ vs 0.20 (pp) | Edits | Strict accuracy |",
              "| 比例 | 模型 | 原生 | 增强后 | 较 0.20（百分点） | 编辑数 | 严格正确率 |"),
           "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for scale,_ in SCALES:
        rows=data["scales"][scale].values()
        prev=scores[scale]["paddle"]["final"]
        n=sum(x["n_strict"] for x in rows)
        for k,name in NEW.items():
            x=scores[scale][k]
            strict=max(0,1-sum(r["engines"][k][4] for r in rows)/n)
            lines.append(f"| {scale}% | {name} | {x['raw']:.3%} | {x['final']:.3%} | {(x['final']-prev)*100:+.3f} | {x['edits']:,} | {strict:.3%} |")
    lines.extend(["",tr("Strict scoring keeps punctuation and case, ignoring whitespace. This is a regression study of English paragraphs. The first 50 passages informed the presets.",
                        "严格口径保留大小写和标点，只去空白。这是英文段落回归测试，最初 50 段参与过配置选择。"),"",
                  tr("### Previous release · 0.20.0a1","### 上一版 · 0.20.0a1")])
    return "\n".join(lines)
