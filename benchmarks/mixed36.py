"""A whole page and its segmented reading are paired observations."""
from pathlib import Path
import json
from html import escape

COLORS=json.loads(Path(__file__).with_name("chart-colors.json").read_bytes())
ENGINES={"glm":"GLM-OCR","tess":"Tesseract.js","vl":"PaddleOCR-VL-1.8",
         "paddle":"PP-OCRv5","windows":"Windows OCR","qwen":"Qwen3-VL-2B"}
SIZES=("100","75","50","all")


def validate(data):
    for key in ["adaptive",*ENGINES]:
        rows=data[key]
        for size in SIZES:
            r=rows[size]
            m=3 if size=="all" else 1
            if (r["n"],r["images"])!=(8077*m,33*m):
                raise ValueError("Unexpected page denominator")
            fields=["whole","mixed","better","worse","whole_calls","mixed_calls"]
            if key!="adaptive":
                fields+=["native","zoom"]
            for f in fields:
                if type(r[f]) is not int or r[f]<0:
                    raise ValueError("Unexpected page metric")
                if size=="all" and r[f]!=sum(rows[x][f] for x in SIZES[:-1]):
                    raise ValueError("Mismatched totals")
            if r["better"]+r["worse"]>r["images"]:
                raise ValueError("Invalid pair count")
    return data


def rate(row,field):
    return max(0,1-row[field]/row["n"])


def chart(data,zh,mobile):
    width,height=(420,841) if mobile else (960,676)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Arial, Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" rx="16" fill="#102237"/>']
    def t(x,y,value,size=14,col="#CCDEEF",weight=400,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{col}" text-anchor="{anchor}">{escape(str(value))}</text>')
    def rule(y):
        parts.append(f'<path d="M16 {y} H{width-16}" stroke="#39526A"/>')
    t(17,32,"0.36 · 混合页面分区识别" if zh else "0.36 · Mixed-page OCR",21,"white",700)
    t(17,58,"24 个自制页面 + 9 个文档片段 · 各三档" if zh else "24 designed pages + 9 document excerpts · 3 sizes",14)
    t(17,81,"英数逐字符正确率 · 100%、75%、50% 合计" if zh else "Alphanumeric accuracy · 100%, 75% and 50% pooled",14)
    rule(96)
    t(17,123,"自动选择 · GLM-OCR + Qwen" if zh else "Adaptive · GLM-OCR + Qwen",16,"white",400)
    r=data["adaptive"]["all"]
    t(17,160,f'{rate(r,"whole"):.3%} → {rate(r,"mixed"):.3%}',26,"#75F0CE",700)
    t(17,184,"0.35 整页读取 → 0.36 分区后按顺序合并" if zh else "0.35 whole crop → 0.36 ordered regions",14)
    t(17,209,("改善 7 张 · 持平 90 张 · 退步 2 张" if zh else "7 improved · 90 tied · 2 regressed"),14,"#FFDA91")
    rule(224)
    t(17,251,"固定引擎 · 同一批 99 张图片" if zh else "Fixed readers · same 99 images",16,"white",700)
    start,step=(10,100) if mobile else (194,188)
    headings=["原图","仅放大 2×","0.35 整页","0.36 分区"] if zh else ["Native","2× only","0.35 whole","0.36 split"]
    for j,label in enumerate(headings):
        t(start+step*(j+.5),281,label,13,"#CFE3F7",700,"middle")
    for i,(key,name) in enumerate(ENGINES.items()):
        r=data[key]["all"]
        top=295+i*(66 if mobile else 42)
        t(17,top+(15 if mobile else 22),name,14,COLORS[key],700)
        for j,k in enumerate(("native","zoom","whole","mixed")):
            v=rate(r,k); x=start+step*(j+.5);y=top+(39 if mobile else 17)
            t(x,y,f"{v:.3%}",14,"#75F0CE" if j==3 else "white",700,"middle")
            for f,c in [(1,"#405976"),(v,COLORS[key])]:
                parts.append(f'<rect x="{x-step*.41}" y="{y+7}" width="{step*.82*f:.5f}" height="5" rx="2" fill="{c}"/>')
    rule(height-116)
    t(17,height-89,"自动模式 · 真实文档子集" if zh else "Adaptive · real document subset",15,"white",700)
    t(17,height-64,"27 张图　100.000% → 99.750%" if zh else "27 crops · 100.000% → 99.750%",14,"#FFDA91")
    t(17,height-39,"整批实测用时 46.03 秒 → 67.26 秒" if zh else "Full batch · 46.03 s → 67.26 s",14)
    t(17,height-16,"满条 100% · 不衡量表格结构或符号是否完全正确" if zh else "Full bar = 100% · ignores case and punctuation.",13)
    return "\n".join(parts+["</svg>",""])


def header(data,zh):
    tag="zh-CN" if zh else "en"
    r=data["adaptive"]["all"]
    alt=("整页与分区的英数正确率" if zh else "Whole vs segmented alphanumeric accuracy")+f' · {rate(r,"whole"):.3%} → {rate(r,"mixed"):.3%}'
    note=("分区改善了双栏阅读顺序，但真实文档子集出现两次退步。普通单区域仍沿用原流程。涉及数值和单位时，请核对原图。"
          if zh else "Segmentation helped on two-column layouts. Two real document crops regressed. Single-crop defaults are unchanged. Verify measurements against the source.")
    link=("[测试方法](benchmarks/mixed36.md) · [按尺寸与场景查看](#ocr-效果对比)" if zh else
          "[Method and limits](benchmarks/mixed36.md) · [Scores by size and task](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/mixed36-{tag}-mobile.svg">',
        f'  <img src="benchmarks/mixed36-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data,zh):
    lines=["### 0.36 · 混合页面" if zh else "### 0.36 · Mixed pages","",
           ("原图和仅放大两列直接识别。后两列用同一组本地模型，分别整图处理或分区处理。主指标忽略大小写、空格和标点。"
            if zh else "Native and 2× are direct controls. Both review paths have the same readers available. The headline ignores case, whitespace and punctuation."),"",
           "| 尺寸 | 自动整页 | 自动分区 | 改善图 | 退步图 |" if zh else "| Size | Whole | Split | Better | Worse |",
           "|---|---:|---:|---:|---:|"]
    for size in SIZES:
        r=data["adaptive"][size]
        label=("合计" if zh else "All") if size=="all" else size+"%"
        lines.append(f'| {label} | {rate(r,"whole"):.3%} | {rate(r,"mixed"):.3%} | {r["better"]} | {r["worse"]} |')
    lines+=["",("<details><summary>六款固定引擎分档对比</summary>" if zh else "<details><summary>Six fixed readers by size</summary>"),"",
            "| 尺寸 | 引擎 | 原图 | 仅放大 | 整页 | 分区 |" if zh else "| Size | Reader | Native | 2× only | Whole | Split |",
            "|---|---|---:|---:|---:|---:|"]
    for size in SIZES:
        for key,name in ENGINES.items():
            r=data[key][size];label=("合计" if zh else "All") if size=="all" else size+"%"
            lines.append("| "+" | ".join([label,name]+[f"{rate(r,m):.3%}" for m in ("native","zoom","whole","mixed")])+" |")
    lines+=["","</details>","",("[方法与局限](benchmarks/mixed36.md) · [使用说明](skills/ocr-context-corrector/references/mixed-page.md)" if zh else
                                     "[Method and limits](benchmarks/mixed36.md) · [Usage](skills/ocr-context-corrector/references/mixed-page.md)"),""]
    return "\n".join(lines)
