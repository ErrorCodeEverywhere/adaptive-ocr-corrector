"""Bounded folder input, paired page review and local batch exports."""
from collections import Counter, defaultdict
import csv
from io import BytesIO, StringIO
import json
import os
from pathlib import Path, PurePosixPath
import re
from typing import Mapping
from zipfile import ZIP_DEFLATED, ZipFile

from .evaluation import evaluate_stages
from .pipeline import Pipeline

IMAGES = (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff")
TEXT = {".txt": "text", ".json": "json", ".tsv": "tsv"}
IMAGE_BYTES = 20 * 1024 * 1024
TEXT_BYTES = 2 * 1024 * 1024
REFERENCE_BYTES = 65536
STAGES = ("raw","reading","preview","final")


def _relative(name):
    if (not isinstance(name,str) or not name or len(name)>2048 or "\\" in name or ":" in name
            or any(p in ("",".","..") for p in name.split("/"))
            or any(ord(x)<32 for x in name)):
        raise ValueError("Expected a relative file name / 文件名无效")
    return name


def _sort(name):
    return tuple((1,int(s)) if s.isascii() and s.isdigit() else (0,s.casefold())
                 for s in re.split(r"([0-9]+)",name))


def plan_batch(names, *, kind="images", references=()):
    """Map relative names to indices. A shared stem must never silently pair two pages."""
    if kind not in ("images","text"):
        raise ValueError("Choose images or text")
    suffixes = IMAGES if kind=="images" else tuple(TEXT)
    sources, answers = [], defaultdict(list)
    ignored = 0
    for i,name in enumerate(names):
        key = _relative(name).casefold()
        if key.endswith(".ref.txt"):
            answers[key[:-8]].append(("input",i))
        elif key.endswith(suffixes):
            sources.append((name,i))
        else:
            ignored += 1
    for i,name in enumerate(references):
        key = _relative(name).casefold()
        if key.endswith(".txt"):
            answers[key[:-8] if key.endswith(".ref.txt") else key[:-4]].append(("reference",i))
    counts = Counter(name.casefold() for name,i in sources)
    stems = Counter(name.casefold().rsplit(".",1)[0] for name,i in sources)
    plan = []
    used = set()
    for name,i in sorted(sources,key=lambda pair:(_sort(pair[0]),pair[0])):
        key = name.casefold()
        stem = key.rsplit(".",1)[0]
        matches = answers.get(key) or answers.get(stem,[])
        error = ""
        answer = None
        if matches:
            if len(matches)>1 or counts[key]>1 or (not answers.get(key) and
                                                  (stems[stem]>1 or stem in counts)):
                error = "Ambiguous reference / 标准答案重名，请用完整文件名加 .ref.txt"
            else:
                answer = matches[0]
                used.add(answer)
        plan.append(dict(name=name,index=i,answer=answer,reference_error=error))
    return dict(items=plan,ignored=ignored,unused=sum(map(len,answers.values()))-len(used))


def decode_image(data):
    """Use the caller's image extras only when an image is actually submitted."""
    from PIL import Image, ImageOps
    from .image import _LIMIT, _pil_frame
    if not 0<len(data)<=IMAGE_BYTES:
        raise ValueError("Choose a nonempty image up to 20 MiB / 图片须非空且不超过 20 MiB")
    with Image.open(BytesIO(data), formats=["PNG","JPEG","BMP","TIFF","WEBP"]) as image:
        if image.width*image.height>_LIMIT or getattr(image,"n_frames",1)!=1:
            raise ValueError("Use one frame up to 16 MP / 仅支持不超过 1600 万像素的单帧图片")
        # exif_transpose copies the entire image even when no rotation is needed.
        image.load()
        if image.getexif().get(274,1) not in range(2,9):
            return _pil_frame(image)
        return _pil_frame(ImageOps.exif_transpose(image))


def score_page(row, reference=None):
    """Score snapshots only. The reference is never added to the row."""
    stages = {k:row[k] for k in STAGES}
    if reference is not None and (not isinstance(reference,str) or "\0" in reference):
        raise ValueError("Invalid reference / 标准答案无效")
    return evaluate_stages(stages,reference).to_dict()


def _files(folder):
    root = Path(folder)
    if not root.is_dir():
        raise ValueError("Select an existing folder")
    def linked(p):
        # Python 3.9–3.11 on Windows have no Path.is_junction().
        if p.is_symlink():
            return True
        if os.name=="nt" and p.is_dir():
            import stat
            return bool(p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        return False
    def fail(exc):
        raise exc
    for path,dirs,files in os.walk(root,followlinks=False,onerror=fail):
        base = Path(path)
        dirs[:] = [d for d in dirs if not linked(base/d)]
        for name in files:
            p = base/name
            if not linked(p) and p.is_file():
                yield p.relative_to(root).as_posix()


def _load(root,name,limit):
    p = Path(root).resolve()
    file = (p/_relative(name)).resolve(strict=True)
    if not file.is_relative_to(p) or not file.is_file():
        raise ValueError("File outside input folder")
    with file.open("rb") as stream:
        data=stream.read(limit+1)
    if len(data)>limit:
        raise ValueError("File exceeds size limit")
    return data


def run_batch(folder, *, pipeline=None, kind="images", references=None, progress=None, cancel=None):
    """Process files in natural order. Reuse the supplied pipeline without closing it."""
    if kind=="images" and (pipeline is None or pipeline.engine is None):
        raise ValueError("Supply a configured image pipeline")
    if references is not None and Path(folder).resolve().is_relative_to(Path(references).resolve()):
        raise ValueError("Choose a separate answer folder or use .ref.txt sidecars")
    pipeline = pipeline or Pipeline()
    names = list(_files(folder))
    refs = list(_files(references)) if references is not None else []
    if references is not None:
        ref_root = Path(references).resolve()
        names = [s for s in names if not (Path(folder)/s).resolve().is_relative_to(ref_root)]
    plan = plan_batch(names,kind=kind,references=refs)
    if not plan["items"]:
        raise ValueError("No supported files in this folder")
    rows = []
    for entry in plan["items"]:
        if cancel and cancel():
            break
        name = entry["name"]
        row = dict(name=name, status="error",reference_error=entry["reference_error"])
        try:
            if kind=="images":
                result = pipeline.run(decode_image(_load(folder,name,IMAGE_BYTES)))
            else:
                fmt = TEXT[PurePosixPath(name).suffix.lower()]
                result = pipeline.correct_result(_load(folder,name,TEXT_BYTES),format=fmt)
            row.update(raw=result.raw,reading=result.reading,preview=result.text,final=result.text,
                       warnings=list(result.warnings),review_required=result.review_required,
                       confirmed=False,timings_ms=result.timings_ms)
            if result.review_evidence is not None:
                row["review_evidence"]=result.review_evidence
            regions = getattr(result.recognition,"regions",())
            row["engines"] = list(dict.fromkeys(r.result.primary for r in regions if r.result))
            if kind=="images" and not row["engines"]:
                backend = getattr(getattr(pipeline.engine,"engine",None),"backend",None)
                row["engines"] = [backend or "configured"]
            if "\0" in result.raw+result.reading or (kind=="text" and not result.reading.strip()):
                raise ValueError("Empty or invalid OCR export")
            reference = None
            if entry["answer"]:
                source,i = entry["answer"]
                try:
                    target = (folder,names[i]) if source=="input" else (references,refs[i])
                    reference = _load(*target,REFERENCE_BYTES).decode("utf-8-sig")
                    if not reference.strip() or len(reference)>12000 or "\0" in reference:
                        raise ValueError("Invalid reference")
                except (OSError,ValueError):
                    reference = None
                    row["reference_error"]="Invalid reference / 请检查标准答案"
            row["evaluation"]=score_page(row,reference)
            row["status"]="ok"
        except Exception as exc:
            # Never export a provider traceback, local path or service payload.
            row["error"]=type(exc).__name__
        rows.append(row)
        if progress:
            progress(len(rows),len(plan["items"]),row)
    return rows


def _cell(value):
    # Quoting alone does not prevent spreadsheet formula interpretation.
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@","\t","\r","\n","＝","＋","－","＠")):
        return "'"+value
    return value


_HEADER = ["index","file","status","engines","project","review_required","confirmed",
                     "reference_chars","raw_errors","reading_errors","preview_errors","final_errors",
                     "raw_accuracy_pct","reading_accuracy_pct","preview_accuracy_pct","final_accuracy_pct",
                     "preview_fixed","preview_introduced","final_fixed","final_introduced","change_pp",
                     "elapsed_ms","warnings","reference_error","error"]


def _csv_row(i,row):
    evaluation=row.get("evaluation") or {}
    scores={s["stage"]:s for s in evaluation.get("stages",[])}
    values=[i,row["name"],row["status"],", ".join(row.get("engines",[])),row.get("project"),
            row.get("review_required"),row.get("confirmed"),evaluation.get("reference_chars")]
    values.extend(scores.get(stage,{}).get("errors") for stage in STAGES)
    values.extend(scores.get(stage,{}).get("accuracy_pct") for stage in STAGES)
    for stage in ("preview","final"):
        values.extend(scores.get(stage,{}).get(k) for k in ("fixed","introduced"))
    n=evaluation.get("reference_chars")
    values.append(100*(scores["raw"]["errors"]-scores["final"]["errors"])/n if n else None)
    values.extend([round(sum(row["timings_ms"].values()),3) if row.get("timings_ms") else None,
                   ", ".join(row.get("warnings",[])),row.get("reference_error"),row.get("error")])
    return [_cell(v) for v in values]


def _page_evidence(value):
    """Export only bounded, recognised evidence fields, never arbitrary metadata."""
    if not isinstance(value,Mapping) or value.get("policy")!="shared":
        raise ValueError("Unknown page evidence")
    boxes,views=value.get("regions"),value.get("views")
    if not isinstance(boxes,list) or len(boxes)>128 or not isinstance(views,list) or not 1<=len(views)<=3:
        raise ValueError("Invalid page evidence")
    for box in boxes:
        if (not isinstance(box,list) or len(box)!=4 or
                not all(type(i) is int and 0<=i<=16000000 for i in box)):
            raise ValueError("Invalid page region")
    candidates=[]
    for view in views:
        if (not isinstance(view,Mapping) or view.get("source") not in ("page","zoom3","zoom4")
                or not isinstance(view.get("text"),str) or len(view["text"])>12000 or "\0" in view["text"]):
            raise ValueError("Invalid page view")
        candidates.append(dict(source=view["source"],text=view["text"]))
    result=dict(policy="shared",regions=boxes,views=candidates)
    if "fields" in value:
        from .technical import export_fields
        result["fields"]=export_fields(value["fields"])
    return result


def _pages(rows):
    """Validate one row at a time. Never transfer a file, draft or reference."""
    seen=False
    for row in rows:
        if not isinstance(row,Mapping) or row.get("status") not in ("ok","error","pending"):
            raise ValueError("Invalid batch result")
        _relative(row["name"])
        item={k:row[k] for k in (*STAGES,"name","status","warnings","review_required","confirmed",
              "project","engines","processing","timings_ms","evaluation","reference_error","error") if k in row}
        if row.get("review_evidence") is not None:
            item["review_evidence"]=_page_evidence(row["review_evidence"])
        if item["status"]=="ok" and not all(isinstance(item.get(k),str) for k in STAGES):
            raise ValueError("Missing page text")
        seen=True
        yield item
    if not seen:
        raise ValueError("Choose results and an export format")


def _write_results(out, items, version, report=None, pages=None):
    """Bound temporary JSON to one page. Write the same JSON inside or outside a ZIP."""
    out.write(('{\n  "version": '+json.dumps(version)+',\n  "items": [\n').encode("utf8"))
    for i,item in enumerate(items,1):
        if i>1:
            out.write(b",\n")
        data=json.dumps(item,ensure_ascii=False,allow_nan=False,indent=2)
        out.write(("    "+data.replace("\n","\n    ")).encode("utf8"))
        if report is not None:
            report.writerow(_csv_row(i,item))
            if item["status"]=="ok":
                stem=re.sub(r"[^\w.-]","_",PurePosixPath(item["name"]).stem)[:80]
                pages.append((f"text/{i:04d}-{stem}.txt",item["final"]))
    out.write(b"\n  ]\n}")


def export_batch(rows, format="zip"):
    """Export an iterable in one pass, preserving page order and failed rows."""
    from . import __version__
    items=_pages(rows)
    if format=="txt":
        return "\n\n".join(f"--- {r['name']} ---\n{r['final']}" for r in items
                           if r["status"]=="ok").encode("utf-8")
    if format=="json":
        out=BytesIO()
        _write_results(out,items,__version__)
        return out.getvalue()
    if format not in ("zip","csv"):
        raise ValueError("Choose results and an export format")
    table=StringIO(newline="")
    report=csv.writer(table,quoting=csv.QUOTE_ALL)
    report.writerow(_HEADER)
    if format=="csv":
        report.writerows(_csv_row(i,row) for i,row in enumerate(items,1))
        return table.getvalue().encode("utf-8-sig")
    # ZipFile can write only one member at a time. Keep only the final texts
    # and CSV until the compressed JSON member has been closed.
    pages=[]
    out=BytesIO()
    with ZipFile(out,"w",ZIP_DEFLATED) as archive:
        with archive.open("results.json","w") as target:
            _write_results(target,items,__version__,report,pages)
        archive.writestr("report.csv",table.getvalue().encode("utf-8-sig"))
        for name,value in pages:
            archive.writestr(name,value.encode("utf8"))
    return out.getvalue()
