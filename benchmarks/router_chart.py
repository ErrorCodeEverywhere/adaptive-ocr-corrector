"""Rebuild the routing comparison from paired edit counts only."""
from html import escape
import json
from pathlib import Path
import re

COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_text("utf8"))


MODES = {"fast":"Fast", "balanced":"Balanced", "accurate":"Accurate", "vl22":"PaddleOCR-VL"}
SIZES = {"100":"14–16", "75":"12", "50":"6–8"}


def summarize(data, prior):
    if not re.fullmatch(r"[0-9][a-zA-Z0-9.+-]{0,16}", data["version"]):
        raise ValueError("Invalid preview version")
    if set(data["scales"]) != set(SIZES) or data["baseline"] != prior["version"]:
        raise ValueError("Missing scale or baseline")
    result = {}
    for scale, group in data["scales"].items():
        old = prior["scales"][scale]
        if set(group) != set(old) or len(group) != 500:
            raise ValueError("Expected the same 500 paragraphs")
        result[scale] = {}
        for key in MODES:
            base = "vl" if key == "vl22" else "glm"
            errors = before = calls = flagged = exact = total = 0
            for ident, row in group.items():
                ref = old[ident]
                if ref["sha"] != row["sha"]:
                    raise ValueError("Unexpected input image")
                e, count, review = row[key]
                if (type(e) is not int or e < 0 or type(count) is not int or not 1 <= count <= 4
                        or type(review) is not int or review not in (0,1)):
                    raise ValueError("Invalid route counts")
                before += ref["engines"][base][2]
                total += ref["n"]
                errors += e
                calls += count
                flagged += review
                exact += e == 0
            result[scale][key] = dict(before=before, edits=errors, total=total, calls=calls,
                                      review=flagged, exact=exact,
                                      old=max(0,1-before/total), new=max(0,1-errors/total))
    return result


def title(zh):
    return "英文 OCR · 三种复核策略" if zh else "English OCR · routing modes"


def alt(stats, zh):
    desc = ("每档 500 段。各行依次为 0.21 和 0.22 的英数正确率。"
            if zh else "500 passages per scale. Alphanumeric accuracy in 0.21 and 0.22.")
    for s in SIZES:
        desc += " "+s+"%"
        for k,name in MODES.items():
            r=stats[s][k]
            desc += f" · {name} {r['old']:.4%} / {r['new']:.4%}"
    return desc


def graphic(stats, version, zh, mobile):
    def tr(a,b):
        return b if zh else a
    width,height = (516,937) if mobile else (982,795)
    pad = 16 if mobile else 30
    top,step = (173,188) if mobile else (165,164)
    span = 100 if mobile else 190
    x1,x2 = (148,260) if mobile else (241,459)
    x3,x4 = (401,471) if mobile else (751,897)
    mint,purple,muted,gold = "#58e6c5","#c3bbff","#b9d2eb","#ffce89"
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc">',
         f'<title id="title">{title(zh)}</title><desc id="desc">{escape(alt(stats,zh))}</desc>',
         '<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#142d46"/><stop offset="1" stop-color="#0d182b"/></linearGradient></defs>',
         f'<rect width="{width}" height="{height}" rx="18" fill="url(#bg)"/>',
         '<g font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" style="font-variant-numeric:tabular-nums">']

    def label(x,y,value,size=16,color="#f8fbff",weight=400,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>')

    label(pad,35,title(zh),21 if mobile else 27,weight=700)
    label(width-pad,35,version+" "+tr("preview","预览版"),15 if mobile else 17,gold,700,"end")
    label(pad,62,tr("500 passages · 139,858 letters and digits per scale",
                    "同一组 500 段英文 · 每档 139,858 个英数字符"),16 if mobile else 18,muted)
    for i,key in enumerate(("accurate","vl22")):
        x=pad+i*(width/2-pad+4)
        before=sum(block[key]["before"] for block in stats.values())
        after=sum(block[key]["edits"] for block in stats.values())
        out.append(f'<rect x="{x}" y="74" width="{width/2-pad-4}" height="58" rx="9" fill="#203b54"/>')
        total = sum(block[key]["total"] for block in stats.values())
        old_rate = max(0, 1-before/total)
        new_rate = max(0, 1-after/total)
        name = tr("GLM + Accurate", "GLM 准确模式") if not i else "PaddleOCR-VL"
        name += tr(" · accuracy", " · 综合正确率")
        label(x+11,95,name,15 if mobile else 17,COLORS["vl" if i else "glm"],700)
        label(x+11,121,f"{old_rate:.3%} → {new_rate:.3%}",18 if mobile else 20,mint,700)
    label(pad,top-11,tr("Profile","方案"),16,muted,700)
    for x,t,c in ((x1+span/2,"0.21",purple),(x2+span/2,"0.22",mint),
                  (x3,tr("Exact","全对"),gold),(x4,tr("Check","复核"),muted)):
        label(x,top-11,t,16 if mobile else 17,c,700,"middle")
    for i,(scale,px) in enumerate(SIZES.items()):
        y=top+i*step
        out.append(f'<path d="M{pad} {y}H{width-pad}" stroke="#3c526c"/>')
        heading=(tr("Original","原尺寸"),tr("Medium","中等尺寸"),tr("Tiny text","小字压力测试"))[i]
        label(pad,y+24,scale+"%  "+heading,18,gold if i==2 else "#ffffff",700)
        label(width-pad,y+24,tr(f"Text ~{px} px",f"字高约 {px} px"),16,muted,400,"end")
        for j,(k,name) in enumerate(MODES.items()):
            r=stats[scale][k]
            line=y+49+j*(38 if mobile else 31)
            label(pad,line+4,name,15 if mobile else 18,COLORS["vl" if k=="vl22" else k],700)
            for x,m,color in ((x1,"old",purple),(x2,"new",mint)):
                label(x+span/2,line,f"{r[m]:.4%}",16 if mobile else 18,color,700,"middle")
                out.append(f'<rect x="{x}" y="{line+4}" width="{span}" height="6" rx="2" fill="#384f68"/>')
                out.append(f'<rect id="r{scale}-{k}-{m}" x="{x}" y="{line+4}" width="{r[m]*span:.6f}" height="6" rx="2" fill="{color}"/>')
            for x,v,color in ((x3,r["exact"],gold),(x4,r["review"],muted)):
                label(x,line+4,str(v) if mobile else f"{v} / 500",16 if mobile else 17,color,600,"middle")
    y=top+step*3
    out.append(f'<path d="M{pad} {y}H{width-pad}" stroke="#3c526c"/>')
    if mobile:
        notes=tr(["Full bar = 100% on letters and digits, ignoring case.",
                  "Exact and Check count images out of 500 in 0.22.",
                  "Check means flagged, including changed previews.",
                  "First three rows compare with GLM in 0.21.",
                  "Last row compares the same VL model before and",
                  "after formatting cleanup. Frozen English test set."],
                 ["满格为 100%，只计英数字符，忽略大小写。",
                  "全对与复核列均为新版每 500 张中的图片数。",
                  "复核含有建议修改的图片，两列可以重叠。",
                  "前三行与 0.21 的 GLM 对比。",
                  "末行对比同一 VL 模型清理排版标记前后。",
                  "本图基于已保存的英文识别输出。"])
    else:
        notes=tr(["Full bar = 100% on letters and digits, ignoring case. Exact and Check refer to 0.22.",
                  "Check counts flagged images, including proposed edits. An exact reading can still require review.",
                  "The first three rows use GLM as the baseline. The last compares PaddleOCR-VL before and after cleanup.",
                  "All four local models were available. Results replay saved outputs on matching English screenshots."],
                 ["满格为 100%，只计英数字符，忽略大小写。全对与复核列为 0.22 的图片数。",
                  "复核表示建议人工检查，包含有修改建议的图片，与全对列可以重叠。",
                  "前三行与 0.21 的 GLM 对比，末行对比 PaddleOCR-VL 清理排版标记前后的结果。",
                  "本次使用四个本地模型在同一批英文截图上的已保存读数，重新运行路由和复核。"])
    for i,note in enumerate(notes):
        label(pad,y+26+i*26,note,15 if mobile else 16,muted)
    return "\n".join(out+["</g>","</svg>",""])


def block(stats,zh):
    tag="zh-CN" if zh else "en"
    links=("[路由与新样本测试](benchmarks/routing.md) · [视觉模型](benchmarks/vision.md) · [Gemini 小样本](benchmarks/model-study.md)"
           if zh else "[Routing and new samples](benchmarks/routing.md) · [Vision profiles](benchmarks/vision.md) · [Gemini subset](benchmarks/model-study.md)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/routing-{tag}-mobile.svg">',
        f'  <img src="benchmarks/routing-{tag}.svg" width="100%" alt="{escape(alt(stats,zh),quote=True)}">',
        "</picture>","",links,"<!-- ocr-chart:end -->"])


def review_counts(data, prior):
    """Only the review decision changes. The text scoreboard remains paired."""
    if data["baseline"] != prior["version"] or set(data["scales"]) != set(SIZES):
        raise ValueError("Expected the same 0.22 baseline")
    totals = {m:[0,0,0] for m in ("fast","balanced","accurate")}
    for scale, rows in data["scales"].items():
        base = prior["scales"][scale]
        if len(rows) != 500 or set(rows) != set(base):
            raise ValueError("Missing samples for review")
        for name,row in rows.items():
            if row["sha"] != base[name]["sha"]:
                raise ValueError("Review hashes differ")
            for mode,counts in totals.items():
                previous = base[name][mode][2]
                current, advisory = row[mode]
                if (any(type(n) is not int or n not in (0,1) for n in row[mode])
                        or previous != current+advisory):
                    raise ValueError("Unaccounted review decision")
                counts[0] += previous
                counts[1] += current
                counts[2] += advisory
    return totals


def review_table(totals, zh):
    lines = [
        "### 0.23 · 人工复核与普通提示" if zh else "### 0.23 · Review requests and advisories",
        "",
        ("| 策略 | 0.22 需复核 | 0.23 需复核 | 降为普通提示 |" if zh else
         "| Mode | 0.22 review | 0.23 review | Advisory only |"),
        "| --- | ---: | ---: | ---: |"]
    for mode,values in totals.items():
        lines.append("| "+mode.title()+" | "+" | ".join(map(str,values))+" |")
    lines.extend(["",
        ("1,500 张图的识别文字均未改变。准确模式降级的 40 张图中，英数均正确，20 张仍有标点或大小写等差异。需要保留原有复核要求时，加上 --strict-review。[测试说明](benchmarks/review.md)" if zh else
         "Output text was unchanged on all 1,500 images. All 40 Accurate advisories matched the reference letters and digits. Twenty still differed under strict scoring. Add --strict-review to retain the prior review threshold. [Evaluation](benchmarks/review.md)")])
    return "\n".join(lines)
