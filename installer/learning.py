"""Local UI bridge. Persist only explicit choices and hand-written dictionary entries."""
from contextlib import closing
from datetime import datetime, timezone
import base64
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from time import perf_counter
import unicodedata
from uuid import uuid4

from adaptive_ocr import postprocess_text
from adaptive_ocr.context import SCHEMA, SEEDS, is_protected, process, slug, vocabulary
from adaptive_ocr.safeguards import changes_meaning, lexicon
from adaptive_ocr.passage import neighbors, tokenize
from adaptive_ocr.transfer import cue_hits


def project_id(name):
    if not isinstance(name, str):
        raise ValueError("Invalid project name / 项目名称无效")
    name = unicodedata.normalize("NFC", name.strip())
    if not name or not any(c.isalnum() for c in name) or not all(c.isalnum() or c in " -_." for c in name):
        raise ValueError("Use letters, numbers, spaces, - or _ / 请使用文字、数字、空格、- 或 _")
    if re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,79}", name) and not name.startswith("ui."):
        return slug(name)
    if len(name.encode()) > 45:
        raise ValueError("Use a shorter name (45 UTF-8 bytes) / 请缩短项目名，最多 45 个 UTF-8 字节")
    return slug("ui." + base64.b32encode(name.encode()).decode().lower().rstrip("="))


def display_name(key):
    if key.startswith("ui."):
        encoded = key[3:].upper()
        try:
            name = base64.b32decode(encoded+"="*(-len(encoded)%8)).decode()
            if project_id(name) == key:
                return name
        except (ValueError, UnicodeError):
            pass
    return key


def word(value):
    if (not isinstance(value, str) or not 1 <= len(value) <= 64 or is_protected(value)
            or not value[0].isalpha() or not value[-1].isalpha()
            or not all(c.isalpha() or c in "-'’" for c in value)):
        raise ValueError("Use a single word without numbers, paths or identifiers / 只支持单词，不能包含数字、路径或编号")
    return value


def valid(value):
    try:
        word(value)
        return True
    except ValueError:
        return False


def items(values, *, required=False, spellings=False):
    if not isinstance(values, list) or len(values)>16 or (required and not values):
        raise ValueError("Enter 1–16 short context cues / 请填写 1 至 16 个上下文关键词")
    out = []
    for x in values:
        if not isinstance(x,str) or not x.strip():
            raise ValueError("Invalid list entry / 列表内容无效")
        x = x.strip()
        if spellings:
            word(x)
        elif (not 2<=len(x)<=64 or is_protected(x) or not x.isprintable()
              or not any(c.isalpha() for c in x) or re.search(r"[,，;；<>]", x)):
            raise ValueError("Use 2–64 character cues without IDs or paths / 每条线索需 2 至 64 个字符，不能含编号或路径")
        else:
            x = x.casefold()
        if x not in out:
            out.append(x)
    return out


def validate_terms(terms):
    if not isinstance(terms,dict) or not 1<=len(terms)<=500:
        raise ValueError("Expected 1–500 terms / 每次导入 1 至 500 个词条")
    parsed = {}
    for name,entry in terms.items():
        word(name)
        if not isinstance(entry,dict) or entry.keys()-{"cues","variants","aliases","exclude"}:
            raise ValueError("Invalid dictionary fields / 词库字段无效")
        parsed[name]=dict(cues=items(entry.get("cues"), required=True),
                          variants=items(entry.get("variants",[]),spellings=True),
                          aliases=items(entry.get("aliases",[])),
                          exclude=items(entry.get("exclude",[])))
        if (set(parsed[name]["cues"]) & set(parsed[name]["exclude"]) or
                name.casefold() in {k.casefold() for k in parsed[name]["variants"]}):
            raise ValueError("Conflicting rule / 目标和误读或正反线索不能相同")
    return vocabulary(parsed,None)


def _state(db,key):
    profiles = {r[0] for r in db.execute("SELECT project FROM profiles") if "@" not in r[0]}
    row = db.execute("SELECT terms FROM profiles WHERE project=?",(key,)).fetchone()
    terms = json.loads(row[0]) if row else {}
    labels = [dict(id=i,raw=a,actual=b,cues=json.loads(tags),source=src)
              for i,a,b,tags,src in db.execute(
                  "SELECT id,raw,actual,cues,source FROM events WHERE project=? "
                  "AND actual IS NOT NULL ORDER BY rowid DESC",(key,))]
    return sorted(profiles),terms,labels


def _revision(key,terms,history):
    return hashlib.sha256(json.dumps([key,terms,history],sort_keys=True).encode()).hexdigest()


def snapshot(path,key):
    profiles,terms,labels=[],{},[]
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            db.execute("BEGIN")
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='profiles'").fetchone():
                profiles,terms,labels=_state(db,key)
    return dict(project=display_name(key), scope=key,
                projects=sorted({display_name(s) for s in profiles}|{"default",display_name(key)}),
                terms=terms, history=labels, revision=_revision(key,terms,labels))


def _apply(path,key,action,body):
    def guard(db):
        _,terms,history=_state(db,key)
        if body.get("revision")!=_revision(key,terms,history):
            raise ValueError("Project changed. Refresh before saving / 项目已变动，请刷新后再保存")
        if action=="confirm":
            for row in history:
                if row["raw"].casefold()==raw.casefold() and set(row["cues"])==set(tags):
                    raise ValueError("Already learned. Retract the existing choice first / 已有相同记录，请先撤回原记录")
        return terms

    if action=="confirm":
        raw=word(body.get("raw"))
        actual=word(body.get("actual"))
        tags=items(body.get("cues"),required=True)
        ident="ui-"+datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")+"-"+uuid4().hex[:16]
        data={"feedback":[dict(id=ident, raw=raw, actual=actual, cues=tags, source="user")]}
    elif action=="undo":
        data={"retract":[slug(body.get("id"))]}
    elif action in ("term","import"):
        entries=validate_terms(body.get("terms"))
        if action=="term" and len(entries)!=1:
            raise ValueError("Edit one term at a time")
    elif action!="delete":
        raise ValueError("Unknown operation")
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with closing(sqlite3.connect(path)) as db,db:
        if action in ("confirm","undo"):
            process(db,data,key,save=True,allow_new=True,confirm_only=True,before_write=guard)
            return
        db.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            db.execute(statement)
        stored = guard(db)
        original=body.get('original')
        if action=="delete" or (action=="term" and original is not None):
            if word(original) not in stored:
                raise ValueError("Unknown term / 没有该词条")
            del stored[original]
        if action in ("term","import"):
            for name,entry in entries.items():
                if name in stored and stored[name]!=entry:
                    raise ValueError("Edit the existing word first / 有同名词条，请单独编辑")
                stored[name]=entry
            if len(stored)>500 or len(json.dumps(stored,ensure_ascii=False).encode())>180000:
                raise ValueError("Dictionary limit reached / 词库上限为 500 条、180 KB")
        db.execute("INSERT OR IGNORE INTO profiles VALUES(?, '[]', '{}')",(key,))
        db.execute("UPDATE profiles SET terms=? WHERE project=?",(json.dumps(stored),key))


def _needs_check(raw, target, context):
    """One occurrence cannot justify changing an ordinary word in later sentences."""
    a,b = raw.casefold(),target.casefold()
    if a == b:
        return True
    # Preserve existing explicit seed suggestions when their own cues support them.
    entry=SEEDS.get(target,{})
    if (raw in entry.get("variants",()) and cue_hits(context,entry.get("cues",()))
            and not cue_hits(context,entry.get("exclude",()))):
        return False
    return a in lexicon() or bool(changes_meaning(a,b))


def review(path,key,text,closed_catalog=False):
    if not isinstance(text,str) or not 1<=len(text)<=12000:
        raise ValueError("Use 1–12000 characters / 请输入 1 至 12000 个字符")
    start = perf_counter()
    tokens=list(tokenize(text,[]))
    eligible=[(i,t) for i,t in enumerate(tokens) if not t.blocked and valid(t.value)]
    fields=[dict(id="t-"+str(i),raw=t.value,context=neighbors(tokens,text,i,1)) for i,t in eligible]
    baseline = postprocess_text(text)
    general = {f.start:f for f in baseline.findings}
    # Keep learned labels and the review revision on the same SQLite snapshot.
    db = (sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
          if path.is_file() else sqlite3.connect(":memory:"))
    with closing(db):
        rows=process(db,{"fields":fields},project=key,closed_catalog=closed_catalog)["fields"]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='profiles'").fetchone():
            _,terms,labels=_state(db,key)
        else:
            terms,labels={},[]
        revision=_revision(key,terms,labels)
    history={}
    for rec in labels:
        history.setdefault(rec["raw"].casefold(),[]).append(rec)
    output=[];segments=[];last=0
    for (i,token),field,r in zip(eligible,fields,rows):
        context=field["context"]
        raw=token.value
        examples=[rec for rec in history.get(raw.casefold(),[]) if cue_hits(context,rec["cues"])]
        verified={raw if rec["actual"]==rec["raw"] else rec["actual"] for rec in examples}
        found=general.get(token.start)
        target=raw;source="";suggest=False
        if len(verified)>1:
            source="conflict"
        elif verified:
            target=next(iter(verified))
            # An explicit exclusion wins over any overlapping positive cue.
            if any(c["word"]==target and c["excluded_by"] for c in r["candidates"]):
                target=raw
                source="conflict"
            else:
                source="learned" if target!=raw else "keep"
                suggest=target!=raw
        elif r["status"]=="suggestion" and valid(r["value"]):
            target=r["value"]
            source=r.get("basis") or "project"
            suggest=r.get("confidence") in ("high","medium")
        elif r["status"]=="review" and any(c["matched"] for c in r["candidates"]):
            source="conflict"
        elif (found and found.raw==raw and valid(found.proposed)
              and not any(c["matched"] or c["excluded_by"] for c in r["candidates"])):
            target=found.proposed
            source="english"
            suggest=found.status=="suggestion" and r["status"]!="keep"
        if source not in ("", "english", "conflict", "keep") and target!=raw:
            if _needs_check(raw,target,context):
                source="check-word"
                suggest=False
        hints=[v for v in context.split() if len(v)>1 and valid(v) and v not in
               {"to","of","as","at","be","by","is","in","for","an","or","and","on","the","was","are","with","it"}]
        candidates=[v for c in r["candidates"] if c["word"]==target for v in c["matched"]]
        if len(verified)==1:
            candidates=sorted({v for ex in examples for v in cue_hits(context,ex["cues"])}) + candidates
        if found and found.raw==raw:
            candidates.extend([v for v in found.evidence if isinstance(v,str) and v.casefold() in hints])
        cues=list(dict.fromkeys(v for v in candidates+hints if 2<=len(v)<=64 and not is_protected(v)))
        value=target if suggest else raw
        output.append(dict(start=token.start,end=token.end,raw=raw,target=target,value=value,
                           source=source,context=context,cues=cues[:6],confirmed=len(verified)==1))
        segments.extend([text[last:token.start], value])
        last=token.end
    segments.append(text[last:])
    return dict(input=text,preview="".join(segments),words=output,revision=revision,
                general=baseline.text, general_ms=baseline.timings_ms["postprocess"],
                review_ms=(perf_counter()-start)*1000)


def dispatch(data,action,payload):
    path=Path(data)/"learning.sqlite3"
    key=project_id(payload.get("project","default"))
    if action=="review":
        return review(path,key,payload.get("text"),payload.get("closed_catalog",False))
    if action=="create":
        # Creating an empty project is idempotent and never replaces its terms.
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with closing(sqlite3.connect(path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            for sql in SCHEMA:
                db.execute(sql)
            db.execute("INSERT OR IGNORE INTO profiles VALUES(?, '[]', '{}')",(key,))
    elif action!="list":
        _apply(path,key,action,payload)
    return snapshot(path,key)
