"""Build the 0.26 accuracy chart and the reproducible comparison table."""
from html import escape
from pathlib import Path
import json

ENGINES = {"glm": "GLM-OCR", "tess": "Tesseract.js"}
SCALES = ("100", "75", "50", "all")
COLORS = json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())


def validate(data):
    for e in ENGINES:
        for size in SCALES:
            row = data[e][size]
            if row["n"] != (68805 if size == "all" else 22935):
                raise ValueError("Unexpected panel denominator")
            for key in "NBGCTK":
                if type(row[key]) is not int or not 0 <= row[key] <= row["n"]:
                    raise ValueError("Invalid distance")
        for key in "NBGCTK":
            if sum(data[e][s][key] for s in SCALES[:-1]) != data[e]["all"][key]:
                raise ValueError("Panel total mismatch")
    return data


def rate(row, key):
    return f"{1 - row[key] / row['n']:.3%}"


def chart(data, zh, mobile, *, precision=False, field=False, cells=False):
    w, h = (420, 866) if mobile else (960, 598)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102237"/>']

    def t(x, y, s, size=14, color="#D2E2F4", weight=400, align="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{align}">{escape(s)}</text>')

    title = "0.26 · 英文名称迁移测试" if zh else "0.26 · English name transfer"
    if precision:
        title = "0.27 · 英文名称的误改风险" if zh else "0.27 · English name collisions"
    if field:
        title = "0.29 · 英文界面与文档" if zh else "0.29 · English apps and documents"
    if cells:
        title = "0.30 · 英文表格局部重读" if zh else "0.30 · Local table retries"
    t(18, 32, title, 21, "#FFFFFF", 700)
    if cells:
        t(18,56,"91 行留出样本 × 3 档 · 英数正确率越高越好" if zh else "91 held-out rows × 3 sizes · higher is better",14)
        t(18,79,"0.29 放大 2 倍加白边 · 0.30 另加局部重读" if zh else "0.29 padded 2× · 0.30 adds local OCR retries",14)
        t(18,101,"每档 7,138 个英数字符 · 提升按百分点计算" if zh else "7,138 characters per size · gain in percentage points",14,"#FFD485")
        headings = ["原生","0.29 放大","0.30 表格","提升"] if zh else ["Native","0.29 (2×)","0.30 cells","Gain (pp)"]
    elif field:
        t(18,56,"127 个测试区域 × 3 档 · 英数正确率越高越好" if zh else "127 held-out crops × 3 sizes · higher is better",14)
        t(18,79,"放大 2 倍加边 · 后两列另加项目复核和通用清理" if zh else "2× padded · last two columns include text review",14)
        t(18,101,"模拟复核最多 20 条 · 无新增自动纠错收益" if zh else "Up to 20 checks · no automatic gain from feedback",14,"#FFD485")
        headings = ["原生","放大加边","0.28 未学","0.29 复核后"] if zh else ["Native","2× OCR","0.28 cold","0.29 trained"]
    else:
        t(18, 56, "120 张合成面板 × 3 档 · 英数正确率越高越好" if zh else "120 synthetic panels × 3 sizes · higher is better", 14)
    if precision:
        t(18,79,"原图与 2 倍放大加边 · 每档 22,812 个英数字符" if zh else "Native vs padded 2× · 22,812 characters per size",14)
        t(18,101,"两版均使用放大图和 500 条纠错记录" if zh else "Both versions use 2× OCR and 500 corrections",14,"#FFD485")
        headings = ["原生", "放大加边", "0.26", "0.27 严格"] if zh else ["Native", "2× OCR", "0.26", "0.27 strict"]
    elif not (field or cells):
        t(18, 79, "放大 2 倍并加边 · 每个引擎 500 条纠错记录" if zh else "2× with padding · 500 corrections per engine", 14)
        t(18, 101, "最后一列额外提供 24 条保留原文的记录" if zh else "Last column adds 24 verified spelling examples", 14, "#FFD485")
        headings = ["放大基线", "0.25", "0.26", "+24 保留"] if zh else ["2× OCR", "0.25", "0.26", "+24 keeps"]
    start, span = (10, 100) if mobile else (196, 186)
    for j, label in enumerate(headings):
        t(start + span*(j+.5), 136, label, 14, "#FFD485" if j == 3 else "#F6FAFF", 700, "middle")
    for i, size in enumerate(SCALES):
        for k, (e, name) in enumerate(ENGINES.items()):
            row = data[e][size]
            top = 151 + (i*2+k)*(84 if mobile else 50)
            if not k:
                out.append(f'<path d="M16 {top} H{w-16}" stroke="#3C5269"/>')
            label = (("合计" if zh else "All") if size == "all" else size+"%")
            t(18, top+(20 if mobile else 29), label, 14, "#FFFFFF", 700)
            t(71, top+(20 if mobile else 29), name, 14, COLORS[e], 700)
            modes = "NBTF" if field else ("NBTP" if precision else "BGTK")
            if cells:
                modes = "NBC"
                gain = 100*(row["B"]-row["C"])/row["n"]
                t(start+span*3.5,top+(47 if mobile else 22),f"{gain:+.3f}",15,"#FFD485",700,"middle")
            best = min(row[m] for m in modes)
            for j, key in enumerate(modes):
                x, y = start+span*(j+.5), top+(47 if mobile else 22)
                ink = "#72F5CE" if row[key] == best else "#ECF2FA"
                t(x,y,rate(row,key),15,ink,700,"middle")
                for fraction, color in ((1, "#40536C"), (1-row[key]/row["n"], COLORS[e])):
                    out.append(f'<rect x="{x-span*.41}" y="{y+9}" width="{span*.82*fraction:.5f}" height="5" rx="2" fill="{color}"/>')
    t(18,h-16,"满条 100% · 绿色数字为行内最高正确率" if zh else "Full bar = 100% · green marks the best in each row",13)
    return "\n".join(out+["</svg>",""])


def header(data, zh):
    tag = "zh-CN" if zh else "en"
    alt = ("放大基线、0.25、0.26、额外 24 条保留记录" if zh else "2× OCR, 0.25, 0.26 and 0.26 with 24 extra keeps")
    for e, name in ENGINES.items():
        alt += " · " + name + " " + " / ".join(rate(data[e]["all"], k) for k in "BGTK")
    note = ("仅用纠错记录时，0.26 在这组易混名称上超过 0.25，仍落后于直接放大。加入模拟保留反馈后，总正确率略高于放大基线，原尺寸两款均退步。"
            if zh else "With corrections alone, 0.26 beat 0.25 on these confusable names but trailed 2× OCR overall. Simulated keep feedback put both engines slightly ahead overall. Both lost accuracy at full size.")
    link = ("[实验条件](benchmarks/transfer26.md) · [原生与放大对照](#ocr-效果对比)" if zh else
            "[Study design](benchmarks/transfer26.md) · [Native and enlarged readings](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->", "<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/transfer26-{tag}-mobile.svg">',
        f'  <img src="benchmarks/transfer26-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>", "", note, "", link, "<!-- ocr-chart:end -->"])


def summary(data, zh):
    lines = ["### 0.26 · 新名称与相似名称" if zh else "### 0.26 · New and confusable names", "",
             "| 引擎 | 尺寸 | 原生 | 放大加边 | 0.25 | 仅上下文 | 0.26 迁移 | 另加 24 条保留 |" if zh else
             "| Engine | Size | Native | 2× padded | 0.25 | Context only | 0.26 transfer | +24 keeps |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for e, name in ENGINES.items():
        for size in SCALES:
            label = ("合计" if zh else "All") if size == "all" else size+"%"
            lines.append("| " + " | ".join([name, label] + [rate(data[e][size], key) for key in "NBGCTK"])+" |")
    lines.extend(["", ("每档 22,935 个英数字符。所有学习列均从放大加边的输出开始，仅计项目层。两款引擎在词库外新词上都没有改进。"
                      if zh else "Each size has 22,935 letters and digits. Learning columns use enlarged, padded OCR and score the project stage alone. Neither engine improved on unseen names outside the catalog."),
                  "", "[Method / 实验方法](benchmarks/transfer26.md) · [Python / Skill](skills/ocr-context-corrector/references/contextual.md)"])
    return "\n".join(lines)
