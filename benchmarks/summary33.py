"""Changes in numeric review requests. Review flags are not automatic repairs."""
def validate(data):
    for e in ("glm","tess"):
        row=data[e]
        if not (0<=row["before"]<=row["after"]<=row["errors"]<=360 and
                row["after"]-row["before"]+row["false_added"]==row["current"]-row["previous"]
                and 0<=row["previous"]<=row["current"]<=360 and row["false_added"]>=0):
            raise ValueError("Invalid review counts")
    return data


def summary(data,zh):
    lines=["### 0.33 · 双引擎数值核对" if zh else "### 0.33 · Two-engine numeric review","",
           ("在另一批 360 张数值图上，先用一个引擎复核，再用另一个引擎查漏。此处只统计去掉空白后仍然不同的字段，保留符号、大小写和数字。核对不会自动改字。"
            if zh else "A separate batch of 360 numeric crops tests what a second engine flags. Here a mismatch must survive removal of whitespace. Case, symbols and digits still count. Cross-checking leaves the primary text unchanged."),"",
           "| 主引擎 | 错误字段 | 原来检出 | 交叉检出 | 新增误报 | 仍漏报 |" if zh else
           "| Primary | Errors | Flagged before | Flagged after | Added false alerts | Still missed |",
           "|---|---:|---:|---:|---:|---:|"]
    for e,name in [("tess","Tesseract.js"),("glm","GLM-OCR")]:
        r=data[e]
        lines.append(f'| {name} | {r["errors"]} | {r["before"]} | {r["after"]} | {r["false_added"]} | {r["errors"]-r["after"]} |')
    return "\n".join(lines+["","[Method / 方法](benchmarks/cross33.md) · [Python / Skill](skills/ocr-context-corrector/references/cross.md)"])
