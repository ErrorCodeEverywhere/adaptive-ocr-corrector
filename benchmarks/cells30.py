"""Table-crop accuracy before downstream text cleanup."""
from pathlib import Path
import runpy
base = runpy.run_path(str(Path(__file__).with_name("transfer26.py")))
ENGINES, SCALES, rate = base["ENGINES"], base["SCALES"], base["rate"]


def validate(data):
    for engine in ENGINES:
        rows=data[engine]
        for size in SCALES:
            row=rows[size]
            if row["n"]!=(21414 if size=="all" else 7138):
                raise ValueError("Unexpected denominator for held-out rows")
            if any(type(row[k]) is not int or not 0<=row[k]<=row["n"] for k in "NBC"):
                raise ValueError("Invalid character distance")
        for key in "NBC":
            if sum(rows[size][key] for size in SCALES[:-1])!=rows["all"][key]:
                raise ValueError("Inconsistent table totals")
    return data


def chart(data,zh,mobile):
    return base["chart"](data,zh,mobile,cells=True)


def header(data,zh):
    tag="zh-CN" if zh else "en"
    alt="原生、放大加边、表格重读" if zh else "Native OCR, padded 2×, cell retries"
    for e,name in ENGINES.items():
        alt+=" · "+name+" "+" / ".join(rate(data[e]["all"],k) for k in "NBC")
    note=("新留出的 91 行中，GLM-OCR 有 5 行受益，Tesseract.js 有 10 行受益。部分行与开发样本来自同一页面。表格模式需手动开启，建议核对每处变化。"
          if zh else "Of 91 held-out rows, 5 benefited with GLM-OCR and 10 with Tesseract.js. Some rows share pages with development examples. Cell retries are optional. Verify each changed preview.")
    link=("[方法和耗时](benchmarks/cells30.md) · [历次正确率](#ocr-效果对比)" if zh else
          "[Method and timing](benchmarks/cells30.md) · [Earlier comparisons](#ocr-comparison)")
    return "\n".join(["<!-- ocr-chart:start -->","<picture>",
        f'  <source media="(max-width: 600px)" srcset="benchmarks/cells30-{tag}-mobile.svg">',
        f'  <img src="benchmarks/cells30-{tag}.svg" width="100%" alt="{alt}">',
        "</picture>","",note,"",link,"<!-- ocr-chart:end -->"])


def summary(data,zh):
    lines=["### 0.30 · 表格局部重读" if zh else "### 0.30 · Local table retries","",
           "| 引擎 | 尺寸 | 原生 | 0.29 放大加边 | 0.30 表格模式 | 提升（百分点） |" if zh else
           "| Engine | Size | Native | 0.29 padded 2× | 0.30 cells | Gain (pp) |",
           "|---|---|---:|---:|---:|---:|"]
    for e,name in ENGINES.items():
        for size in SCALES:
            label=("合计" if zh else "All") if size=="all" else size+"%"
            r=data[e][size]
            gain=100*(r["B"]-r["C"])/r["n"]
            lines.append("| "+" | ".join([name,label]+[rate(r,k) for k in "NBC"]+[f"{gain:+.3f}"])+" |")
    lines+=["",("每档 7,138 个英数字符。比较同一份放大读数和局部重读预览，不含后续通用清理。37 张原尺寸样本的总耗时分别变为 1.98 倍和 1.49 倍。"
               if zh else "Each size contains 7,138 alphanumeric characters. Both versions share the enlarged reading. Scores exclude later cleanup. On 37 full-size crops, elapsed time rose to 1.98× and 1.49× respectively."),"",
            "[Method / 方法](benchmarks/cells30.md) · [Python / Skill](skills/ocr-context-corrector/references/cells.md)"]
    return "\n".join(lines)
