"""Read selected local data files without executing any project code."""
import csv
import io
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import re

from .chinese import segment_chinese
from .sentence_first import COMMON

MAX_BYTES = 2_000_000
MAX_FILES = 32
MAX_TERMS = 8_000
DEFAULT_FILES = ("catalog.json", "glossary.tsv", "glossary.csv", "terms.txt", "glossary.json")
_TERM = re.compile(r"[A-Za-z]{3,40}(?:[ -][A-Za-z]{2,32}){0,3}|[一-鿿]{2,16}")
_CUE = re.compile(r"[A-Za-z]{2,30}|[一-鿿]{2,16}")
_SECRET = re.compile(r"secret|password|apikey|api_key|credential|private.key|access.token|e.mail|address|phone|author|username|contact", re.I)
_DOMAIN = {
    "travel": {"车站", "景点", "station", "transit"},
    "software": {"module", "plugin", "library", "package", "script", "service", "接口", "模块", "组件"},
    "game": {"merchant", "district", "relic", "character", "quest", "inventory", "背包", "道具", "关卡"},
    "catalog": {"product", "brand", "model", "item", "price", "商品", "品牌", "品种", "花园"},
    "research": {"data", "dataset", "experiment", "sensor", "method", "sample", "测站", "传感器", "研究", "方法", "实验", "算法", "species", "study", "analysis", "results", "仪器", "样品"},
}


def compact(term):
    return re.sub(r"[ -]", "", term).casefold()


def _check_path(root, name):
    if not isinstance(name,(str,Path)):
        raise ValueError("Expected a relative path")
    rel = Path(name)
    if (rel.is_absolute() or rel.drive or not rel.parts
            or any(k.startswith(".") or ":" in k for k in rel.parts)
            or rel.suffix.lower() not in (".txt",".md",".json",".tsv",".csv")
            or _SECRET.search(rel.name)):
        raise ValueError("Select a local vocabulary or documentation file under the project root")
    path = root
    for component in rel.parts:
        path = path / component
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise ValueError("Linked paths are not accepted")
    if not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
        raise ValueError("Invalid project file")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Project vocabulary exceeds 2 MB")
    return path


def _cues(values):
    return {s.casefold() for value in values for s in _CUE.findall(value)
            if s.casefold() not in COMMON and not _SECRET.search(s)}


def extract(text, suffix):
    entries = defaultdict(set)
    def add(value, context):
        if not isinstance(value,str):
            return
        word = ' '.join(value.split())
        if (len(word)>64 or not _TERM.fullmatch(word) or _SECRET.search(word)
                or word.casefold() in COMMON):
            return
        entries[word].update(_cues(context) - {word.casefold()})
        if len(entries)>MAX_TERMS:
            raise ValueError("Too many project terms")

    if suffix==".json":
        def visit(node, context=()):
            if isinstance(node,dict):
                if isinstance(node.get("term"),str):
                    hints=node.get("cues",[])
                    if isinstance(hints,str):
                        hints=[hints]
                    if not isinstance(hints,list) or any(not isinstance(c,str) for c in hints):
                        raise ValueError("Term cues must be strings")
                    add(node["term"], list(context)+hints)
                    return
                for key,value in node.items():
                    if _SECRET.search(key) or key.startswith("."):
                        continue
                    visit(value, context+(key,))
            elif isinstance(node,list):
                for value in node:
                    visit(value,context)
            elif isinstance(node,str):
                add(node,context)
        visit(json.loads(text))
    elif suffix in (".csv",".tsv"):
        reader=csv.DictReader(io.StringIO(text), delimiter="\t" if suffix==".tsv" else ",")
        if not reader.fieldnames or "term" not in reader.fieldnames:
            raise ValueError("Expected a term column")
        for row in reader:
            add(row.get("term"),[row.get("cues") or "",row.get("category") or ""])
    elif suffix==".txt":
        for line in text.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            word,_,context=line.partition("\t")
            add(word,[context])
    else:
        # Plain prose needs independent line contexts. Never follow links or commands.
        evidence=defaultdict(set)
        fenced=False
        for line in text.splitlines():
            if line.strip().startswith(("\x60\x60\x60","~~~")):
                fenced=not fenced
                continue
            if fenced or _SECRET.search(line) or any(s in line for s in ("@","://","\\","/","<!--")):
                continue
            words=re.findall(r"(?<![A-Za-z0-9_])[A-Za-z]{5,32}(?![A-Za-z0-9_])",line)
            words+= [w for w in segment_chinese(line) if len(w)>=2] if re.search("[一-鿿]",line) else []
            for i,word in enumerate(words):
                if word.casefold() in COMMON:continue
                around=words[max(0,i-3):i]+words[i+1:i+4]
                if len(evidence)>MAX_TERMS*4:
                    raise ValueError("Too many unique words for project extraction")
                if len(evidence[word])<8:
                    evidence[word].add(tuple(around))
        for word,contexts in evidence.items():
            if len(contexts)>=2:
                add(word,[w for c in sorted(contexts)[:4] for w in c])
    return {w:sorted(c)[:24] for w,c in sorted(entries.items())}


def read_sources(root, files=None):
    root=Path(root).resolve(strict=True)
    if not root.is_dir() or isinstance(files,(str,bytes)):
        raise ValueError("Provide a directory and an optional list of relative file names")
    if files is None:
        files=[n for n in DEFAULT_FILES if (root/n).is_file()]
    else:
        files=list(files)
    if not files or len(files)>MAX_FILES:
        raise ValueError("Select 1 to 32 trusted source files")
    snapshots={}
    for name in files:
        path=_check_path(root,name)
        key=path.relative_to(root).as_posix()
        if key.casefold() in {path.casefold() for path in snapshots}:
            raise ValueError("Duplicate file")
        with path.open("rb") as stream:
            data=stream.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES:
            raise ValueError("File grew during reading")
        terms=extract(data.decode("utf-8-sig"),path.suffix.lower())
        if not terms:
            raise ValueError("No eligible terms in "+key)
        snapshots[key]=(sha256(data).hexdigest(),terms)
    if len({t for _,ts in snapshots.values() for t in ts})>MAX_TERMS:
        raise ValueError("Select at most 8000 project terms")
    return snapshots


def infer_domain(entries):
    words=set()
    for term,cues in entries.items():
        words.add(term.casefold())
        words.update(cues)
    counts=Counter({name:len(words & keys) for name,keys in _DOMAIN.items()})
    leaders=counts.most_common()
    if not leaders or leaders[0][1]<2 or (len(leaders)>1 and leaders[0][1]==leaders[1][1]):
        return "unknown"
    return leaders[0][0]
