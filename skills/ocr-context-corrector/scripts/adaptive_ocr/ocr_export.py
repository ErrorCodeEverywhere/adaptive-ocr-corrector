"""Local, dependency-free import of OCR exports. No files or models are opened."""
from dataclasses import dataclass, field
import json
from math import ceil, floor, isfinite
from typing import Mapping, Optional

from .layout import _box, _score
from .native_tesseract import parse_tsv


@dataclass(frozen=True)
class ExportLine:
    text: str
    box: Optional[tuple] = None
    score: Optional[float] = None


@dataclass(frozen=True)
class OCRExport:
    """Line geometry is in the exporting engine's coordinates, when supplied."""
    raw: str
    text: str
    lines: tuple
    warnings: tuple
    review_required: bool
    payload: object = field(repr=False)


def _select(data, path):
    if not isinstance(path, str) or not path or len(path)>512:
        raise ValueError("Supply a dot-separated path to an OCR result")
    for part in path.split("."):
        if isinstance(data, Mapping) and part and part in data:
            data = data[part]
        elif (isinstance(data, (list, tuple)) and part.isascii() and part.isdigit()
              and len(part) <= 9 and int(part)<len(data)):
            data = data[int(part)]
        else:
            raise ValueError("OCR result field not found / 未找到指定的文字字段")
    return data


def _bounds(box):
    if box is None:
        return None
    if not isinstance(box, (list, tuple)) or len(box)!=4:
        raise ValueError("Expected four coordinates or four corners")
    if all(isinstance(p, (list,tuple)) and len(p)==2 for p in box):
        xs, ys = zip(*box)
        if not all(type(v) in (float,int) and 0 <= v <= 2**31-1 and isfinite(v) for v in xs+ys):
            raise ValueError("Invalid OCR polygon")
        box = min(xs),min(ys),max(xs),max(ys)
    if not all(type(v) in (float,int) and 0 <= v <= 2**31-1 and isfinite(v) for v in box):
        raise ValueError("Invalid OCR box")
    if box[0] >= box[2] or box[1] >= box[3]:
        raise ValueError("Empty or inverted OCR box")
    return _box((floor(box[0]),floor(box[1]),ceil(box[2]),ceil(box[3])))


def _line(item):
    if isinstance(item, str):
        return ExportLine(item)
    if isinstance(item, Mapping):
        text, box = item.get("text"), item.get("box")
        score = item.get("score", item.get("confidence"))
    elif isinstance(item, (list,tuple)) and len(item)==3:
        box, text, score = item
    elif (isinstance(item, (list,tuple)) and len(item)==2 and
          isinstance(item[1], (list,tuple)) and len(item[1])==2):
        box, (text,score) = item
    else:
        raise ValueError("Unsupported OCR line / 不支持的识别行格式")
    if not isinstance(text, str):
        raise ValueError("Each OCR line needs a text string")
    if type(score) is int and score not in (0,1):
        raise ValueError("Expected confidence between 0 and 1")
    if score is not None:
        _score(score)
    return ExportLine(text, _bounds(box), score)


def _rows(value):
    if isinstance(value, Mapping):
        if "rec_texts" in value:
            texts = value["rec_texts"]
            if not isinstance(texts, (list,tuple)):
                raise ValueError("rec_texts must be an array")
            empty = [None]*len(texts)
            boxes = value.get("rec_boxes", value.get("rec_polys", empty))
            scores = value.get("rec_scores", empty)
            if not all(isinstance(seq,(list,tuple)) and len(seq)==len(texts)
                       for seq in (boxes,scores)):
                raise ValueError("OCR text, boxes and scores must have equal lengths")
            return tuple(_line(row) for row in zip(boxes,texts,scores))
        value = value.get("lines")
    if not isinstance(value, (list,tuple)):
        raise ValueError("Expected text, lines or rec_texts. Use text_path for a nested result.")
    if all(isinstance(line,str) for line in value):
        return tuple(ExportLine(line) for line in value)
    if any(isinstance(line,str) for line in value):
        raise ValueError("Mixed OCR line formats")
    return tuple(_line(line) for line in value)


def parse_ocr_output(data, *, format="json", text_path=None):
    """Read UTF-8 text, Tesseract TSV, or a JSON object, string or line array."""
    if isinstance(data, bytes):
        data = data.decode("utf-8-sig")
    if format not in ("text", "tsv", "json") or (text_path is not None and format!="json"):
        raise ValueError("Use text, tsv or json. Field paths require JSON.")
    if format != "json" and not isinstance(data, str):
        raise ValueError("Supply UTF-8 text")
    warnings = []
    review = False
    lines = ()
    raw = None
    if format == "text":
        text = data
    elif format == "tsv":
        lines = tuple(ExportLine(line.text,line.box,line.score) for line in parse_tsv(data))
        text = "\n".join(line.text for line in lines)
    else:
        if isinstance(data, str):
            try:
                data = json.loads(data.lstrip("\ufeff"))
            except (json.JSONDecodeError, RecursionError) as exc:
                raise ValueError("Invalid OCR JSON / 无效的 OCR JSON") from exc
        value = data if text_path is None else _select(data,text_path)
        if (text_path is None and isinstance(value, Mapping) and "code" in value
                and "data" in value and not any(k in value for k in ("text","lines","rec_texts"))):
            if value["code"]==101:
                value=""
            elif value["code"]==100 and isinstance(value["data"],list) and all(
                    isinstance(x,Mapping) and "box" in x and "text" in x for x in value["data"]):
                value=value["data"]
        for obj in ((data,) if value is data else (data,value)):
            if isinstance(obj, Mapping):
                flags = obj.get("warnings", ())
                if isinstance(flags, str):
                    flags = (flags,)
                if not isinstance(flags, (tuple,list)) or not all(isinstance(f,str) for f in flags):
                    raise ValueError("Warnings must be strings")
                warnings.extend(flags)
                review = review or bool(obj.get("review_required") or obj.get("review"))
        if isinstance(value, str):
            text = value
        elif isinstance(value, Mapping) and "text" in value:
            text,raw = value["text"],value.get("raw")
            if "lines" in value or "rec_texts" in value:
                lines = _rows(value)
        else:
            rows = _rows(value)
            text = "\n".join(row.text for row in rows)
            if any(row.box is not None or row.score is not None for row in rows):
                lines = rows
    if not isinstance(text,str) or (raw is not None and not isinstance(raw,str)):
        raise ValueError("OCR text must be a string")
    text.encode("utf-8")
    raw = text if raw is None else raw
    raw.encode("utf-8")
    return OCRExport(raw, text, lines, tuple(dict.fromkeys(warnings)),
                     bool(review or warnings or not text.strip() or raw!=text), data)
