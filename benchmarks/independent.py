"""Render the pre-registered 0.24 comparison from distances. No OCR dependencies."""
from html import escape
import json
from pathlib import Path
import re

COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_text("utf8"))
ENGINES = {"pp":"PP-OCRv5", "windows":"Windows OCR", "tess":"Tesseract.js",
           "glm":"GLM-OCR", "qwen":"Qwen3-VL-2B", "vl":"PaddleOCR-VL-1.8"}
KEYS = {"paddle": "pp", "windows":"windows", "tess":"tess",
        "glm":"glm", "qwen":"qwen", "vl":"vl"}
STAGES = ("native", "zoom", "border", "auto")
SCALES = {"100":"14–18", "75":"9–14", "50":"7–9"}
FAMILIES = {"rust":150, "sqlite":150, "astro":100, "ui":100}
FIELDS = [e+"_"+s for e in ENGINES for s in STAGES] + [
    "windows_solo","tess_solo","pp_selected","fast","balanced","accurate"]


def require(value, reason):
    if not value:
        raise ValueError(reason)


def aggregate(data):
    require(data["fields"] == FIELDS, "Unknown independent study columns")
    require(re.fullmatch(r"[0-9][a-zA-Z0-9.+-]{0,16}", data["version"]), "Bad version")
    blocks = data["scales"]
    require(set(blocks)==set(SCALES), "All three sizes required")
    ref = {k:(r["n"],r["strict"],r["family"],r["margin"]) for k,r in blocks["100"].items()}
    require(len(ref)==500 and sum(x[0] for x in ref.values())==101371
            and sum(x[1] for x in ref.values())==104878, "Reference count changed")
    seen, out = set(), {}
    for size, group in blocks.items():
        require(set(group)==set(ref), "Unpaired image IDs")
        require(sum(r["margin"]==0 for r in group.values())==250, "Unequal margin groups")
        for family, count in FAMILIES.items():
            require(sum(r["family"]==family for r in group.values())==count, "Wrong source count")
        for k,r in group.items():
            require((r["n"],r["strict"],r["family"],r["margin"])==ref[k], "Reference mismatch")
            require(r["margin"] in (0,12) and 0<r["n"]<=r["strict"], "Invalid crop data")
            require(re.fullmatch(r"[a-f0-9]{64}",r["sha"]) and r["sha"] not in seen, "Bad frame hash")
            seen.add(r["sha"])
            for field in ("edits","edits_strict"):
                require(len(r[field])==len(FIELDS) and
                        all(type(e) is int and e>=0 for e in r[field]),"Invalid edit distance")
    for size in (*SCALES,"all"):
        rows = [r for s, group in blocks.items() if size in (s,"all") for r in group.values()]
        n = sum(r["n"] for r in rows)
        strict = sum(r["strict"] for r in rows)
        out[size] = {}
        for i,field in enumerate(FIELDS):
            e = sum(r["edits"][i] for r in rows)
            e2 = sum(r["edits_strict"][i] for r in rows)
            out[size][field] = dict(n=n, edits=e, strict_edits=e2, value=max(0,1-e/n),
                                    strict=max(0,1-e2/strict),
                                    exact=sum(r["edits"][i]==0 for r in rows))
    return out


def delta(a,b):
    return f"{(b['value']-a['value'])*100:+.3f}".replace("-","−")


def percent(a):
    return f"{a['value']:.3%}"+("*" if a["edits"]>a["n"] else "")


def alt(scores,zh):
    desc = ("每档 500 段，依次为原图、只放大 2 倍、放大加边、自动处理的英数正确率。"
            if zh else "500 passages per scale. Alphanumeric accuracy on original, 2×, 2× with border and automatic review.")
    for scale in SCALES:
        desc += f" {scale}%"
        for e,name in ENGINES.items():
            desc += " · "+name+" "+" / ".join(percent(scores[scale][e+"_"+s]) for s in STAGES)
        desc += " · Accurate "+percent(scores[scale]["accurate"])
    return desc


def header(data,scores,zh):
    tag="zh-CN" if zh else "en"
    link=("[新来源、计分与限制](benchmarks/independent.md) · [分档对比](#ocr-效果对比)"
          if zh else "[New sources, scoring and limits](benchmarks/independent.md) · [Comparison by size](#ocr-comparison)")
    require(scores["all"]["glm_zoom"]["edits"] == 120 and
            scores["all"]["accurate"]["edits"] == scores["all"]["glm_border"]["edits"] == 109,
            "Update study findings before changing the 0.24 headline")
    note = ('**本次 1,500 张图上，GLM-OCR 放大两倍并加 32 像素白边，与准确模式的输出逐张相同。** 相比只放大，准确模式少了 11 次英数编辑，综合正确率提高 0.0036 个百分点。' if zh else '**On this test, GLM-OCR with 2× enlargement and a 32 px border matched Accurate on all 1,500 images.** Against 2× enlargement alone, the difference was +0.0036 percentage points, or 11 fewer alphanumeric edits.')
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/independent-{tag}-mobile.svg">',
        f'  <img src="benchmarks/independent-{tag}.svg" width="100%" alt="{escape(alt(scores,zh),quote=True)}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def svg(data,scores,zh,mobile):
    def tr(en,cn):return cn if zh else en
    w,h=(584,1256) if mobile else (1040,1076)
    pad=16 if mobile else 30
    start,step=(210,279) if mobile else (204,242)
    gap=10 if mobile else 20
    x0=164 if mobile else 242
    span=(w-pad-x0-gap*3)/4
    fg,pale,gold,mint="#f5f9ff","#c7d8eb","#ffce89","#62edd1"
    colors=(pale,"#b6acff","#7fd0ff",mint)
    title=tr("Independent English OCR test","英文 OCR · 新来源验证")
    subtitle=tr("500 passages · 101,371 letters and digits per scale",
                "同一批 500 段英文 · 每档 101,371 个英数字符")
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="title desc">',
       f'<title id="title">{title}</title><desc id="desc">{escape(alt(scores,zh))}</desc>',
       '<defs><linearGradient id="ink" x2="1" y2="1"><stop stop-color="#132d47"/><stop offset="1" stop-color="#0c172a"/></linearGradient></defs>',
       f'<rect width="{w}" height="{h}" rx="20" fill="url(#ink)"/>',
       '<g font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" style="font-variant-numeric:tabular-nums">']
    def text(x,y,t,size=17,c=fg,weight=400,align="start"):
        s.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{weight}" text-anchor="{align}">{escape(t)}</text>')
    def line(y):
        s.append(f'<path d="M{pad} {y}H{w-pad}" stroke="#3a536c"/>')
    text(pad,36,title,24 if mobile else 28,fg,700)
    text(w-pad,35,data["version"],18,gold,700,"end")
    text(pad,62,subtitle,17 if mobile else 18,pale)
    text(pad,91,tr("Overall accuracy · higher is better","三档综合正确率（越高越好）"),18,gold,700)
    names=tr(("GLM raw","GLM 2×","GLM 2× + pad","Accurate"),("GLM 原生","GLM 放大","GLM 放大加边","准确模式"))
    width=(w-2*pad-gap*3)/4
    for i,key in enumerate(("glm_native","glm_zoom","glm_border","accurate")):
        x=pad+i*(width+gap)
        s.append(f'<rect x="{x}" y="103" width="{width}" height="63" rx="10" fill="#203950"/>')
        text(x+width/2,126,names[i],16 if mobile else 17,COLORS["glm"] if i<3 else gold,700,"middle")
        text(x+width/2,153,percent(scores["all"][key]),20 if mobile else 23,fg,700,"middle")
    text(pad,start-11,tr("Engine","引擎"),17,pale,700)
    cols=tr(("Raw","2× only","2× + pad","Auto¹"),("原生","只放大 2×","放大加边","自动处理¹"))
    for i,name in enumerate(cols):
        text(x0+span/2+i*(span+gap),start-11,name,16 if mobile else 18,colors[i],700,"middle")
    for i,(scale,px) in enumerate(SCALES.items()):
        y=start+i*step
        line(y)
        text(pad,y+23,scale+"%  "+(tr("Original","原尺寸"),tr("Medium","中等尺寸"),tr("Tiny text","小字压力测试"))[i],19,gold if i==2 else fg,700)
        text(w-pad,y+23,tr(f"Text ~{px} px",f"字高约 {px} px"),16,pale,400,"end")
        for j,(c,key) in enumerate(KEYS.items()):
            yy=y+48+j*(36 if mobile else 30)
            text(pad,yy+4,ENGINES[key],15 if mobile else 17,COLORS[c],700)
            for col,stage in enumerate(STAGES):
                r=scores[scale][key+"_"+stage]
                x=x0+col*(span+gap)
                text(x+span/2,yy,percent(r),16 if mobile else 17,colors[col],700,"middle")
                s.append(f'<rect x="{x}" y="{yy+5}" width="{span}" height="6" rx="2" fill="#364b64"/>')
                s.append(f'<rect id="s{scale}-{key}-{stage}" x="{x}" y="{yy+5}" width="{r["value"]*span:.6f}" height="6" rx="2" fill="{colors[col]}"/>')
        z=scores[scale]
        text(pad,y+step-11,tr("Accurate","准确模式"),16,gold,700)
        text(x0,y+step-11,percent(z["accurate"]),17,gold,700)
        change=delta(z["glm_zoom"],z["accurate"])
        text(w-pad,y+step-11,tr(f"{change} pp vs GLM 2× only",f"较 GLM 只放大 {change} 个百分点"),16,fg,500,"end")
    end=start+step*3
    line(end)
    if mobile:
        notes=tr(["Full bar = 100%. Case, spaces and punctuation are ignored.",
                  "2× doubles each side. Pad adds 32 white pixels on each edge.",
                  "¹ First three rows allow Paddle line retries. GLM and Qwen",
                  "use 2× with padding. VL keeps the input size and reviews text.",
                  "Accurate checks multiple readers. The OCR logic is frozen at 0.23.",
                  "Repetitions and truncated responses are included."],
                 ["满格为 100%。只计英数字符，忽略大小写、空白和标点。",
                  "放大将宽和高各增至两倍。加边在四周各加 32 像素白边。",
                  "¹ 前三行允许 Paddle 行重读。GLM 和 Qwen 放大并加边。",
                  "VL 保持原尺寸并复核文字。准确模式调用多引擎交叉检查。",
                  "识别逻辑冻结于 0.23。界面组使用公开文案重新渲染。",
                  "保留重复输出和生成截断等异常结果。"])
    else:
        notes=tr(["Full bar = 100%. Only letters and digits count, ignoring case. Padding adds 32 white pixels per side after 2×.",
                  "¹ PP-OCRv5, Windows and Tesseract.js can retry lines with Paddle. GLM and Qwen use 2× plus padding.",
                  "VL keeps the original size. Accurate checks multiple readers. The 0.23 OCR code was frozen before testing.",
                  "Rendered paragraphs and UI strings. Repetitions and truncated responses are included."],
                 ["满格为 100%，只计英数字符，忽略大小写。放大将宽高各增至两倍，白边为每侧 32 像素。",
                  "¹ 前三行可使用 Paddle 局部重读。GLM、Qwen 放大加边，VL 保留原尺寸再复核。",
                  "准确模式调用多个引擎交叉检查。使用冻结的 0.23 识别逻辑。界面文字来自公开文案的重新渲染。",
                  "保留重复输出和生成截断等异常结果。"])
    for i,note in enumerate(notes):
        text(pad,end+26+i*(29 if mobile else 28),note,16,pale)
    return "\n".join(s+["</g>","</svg>",""])


def table(scores,zh):
    tr=lambda en,cn:cn if zh else en
    lines=[tr("### 0.24 · New sources, frozen 0.23 recognizers","### 0.24 · 新来源，冻结 0.23 识别逻辑"),"",
           tr("We compared the same GLM-OCR weights with and without resizing. Accurate adds English review and cross-checking. The two automatic profiles are separate from a simple 2× resize.",
              "各组使用同一份 GLM-OCR 权重。准确模式在放大加边后加入英文复核和多引擎交叉检查。均衡模式按条件追加核对。"),"",
           tr("| Scale | GLM raw | 2× only | 2× + pad | Balanced | Accurate | vs raw (pp) | vs 2× (pp) | vs 2× + pad (pp) |",
              "| 比例 | GLM 原生 | 只放大 | 放大加边 | 均衡模式 | 准确模式 | 较原生（百分点） | 较放大（百分点） | 较放大加边（百分点） |"),
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for size,group in scores.items():
        name=size+"%" if size!="all" else tr("Overall","合计")
        base=[group["glm_"+s] for s in ("native","zoom","border")]
        cells=[percent(x) for x in [*base,group["balanced"],group["accurate"]]]
        cells.extend(delta(x,group["accurate"]) for x in base)
        lines.append("| "+" | ".join([name,*cells])+" |")
    lines.extend(["",tr("Changes are in percentage points, computed before rounding. [Counts and methods](benchmarks/independent.md).",
                        "变化以百分点计，使用未舍入分数。[计数和测试方法](benchmarks/independent.md)。")])
    return "\n".join(lines)
