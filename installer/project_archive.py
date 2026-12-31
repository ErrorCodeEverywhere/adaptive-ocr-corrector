"""Portable, project-scoped learning backups. Restore only into an unused name."""
from contextlib import closing
import json
import re
import sqlite3
from uuid import uuid4

from adaptive_ocr.context import SCHEMA, slug
from adaptive_ocr.processing import ProcessingHistory
from learning import project_id, snapshot, validate_terms, word, items
from setup_core import PREPARATION


LIMIT = 16*1024*1024
FORMAT = "adaptive-ocr-project-1"


def _validate(data):
    if not isinstance(data,dict) or data.get("format")!=FORMAT:
        raise ValueError("Choose a project backup / 请选择项目备份文件")
    project_id(data["project"])
    terms=data["terms"]
    if not isinstance(terms,dict) or len(json.dumps(terms,ensure_ascii=False).encode())>180000:
        raise ValueError("Invalid dictionary / 词库无效")
    if terms:
        terms=validate_terms(terms)
    history=data["history"]
    if not isinstance(history,list):
        raise ValueError("Invalid history")
    labels=[]
    seen=set()
    for entry in history:
        ident=slug(entry["id"])
        if ident in seen or entry["source"] not in ("user","image"):
            raise ValueError("Invalid learning record / 无效的学习记录")
        seen.add(ident)
        labels.append((ident,word(entry["raw"]),word(entry["actual"]),entry["source"],
                       json.dumps(items(entry["cues"],required=True))))
    trials=[]
    paused=[]
    if not isinstance(data["processing"],dict):
        raise ValueError("Invalid processing history")
    for engine,group in data["processing"].items():
        if engine not in PREPARATION or type(group["paused"]) is not bool or not isinstance(group["records"],list):
            raise ValueError("Unknown processing history / 无效的处理记录")
        pair=(engine+"-page-v1",PREPARATION[engine])
        if group["paused"]:
            paused.append(pair)
        fingerprints=set()
        for row in group["records"]:
            fingerprint=row["fingerprint"]
            counts=[row[k] for k in ("chars","baseline","direct","prepared")]
            if (not re.fullmatch("[a-f0-9]{64}",fingerprint) or fingerprint in fingerprints
                    or row["profile"] not in ("1-9","10-12","13-18","19+")
                    or not all(type(v) is int and 0<=v<=12000 for v in counts) or counts[0]<20
                    or not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d",row["created"])):
                raise ValueError("Invalid processing record / 无效的处理记录")
            fingerprints.add(fingerprint)
            trials.append((*pair,uuid4().hex,fingerprint,row["profile"],*counts,row["created"]))
    return terms,labels,trials,paused


def backup(folder, project):
    key=project_id(project)
    state=snapshot(folder/"learning.sqlite3",key)
    data=dict(format=FORMAT,project=state["project"],terms=state["terms"],
              history=state["history"],processing={})
    path=folder/"processing.sqlite3"
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            db.row_factory=sqlite3.Row
            db.execute("BEGIN")
            for engine,mode in PREPARATION.items():
                scope=(key,engine+"-page-v1",mode)
                records=[dict(row) for row in db.execute(
                    """SELECT fingerprint,profile,chars,baseline,direct,prepared,created FROM trials
                       WHERE project=? AND reader=? AND mode=? ORDER BY rowid""",scope)]
                stop=db.execute("SELECT 1 FROM paused WHERE project=? AND reader=? AND mode=?",scope).fetchone()
                if records or stop:
                    data["processing"][engine]=dict(records=records,paused=bool(stop))
    _validate(data)
    if len(json.dumps(data,ensure_ascii=False).encode())>LIMIT:
        raise ValueError("Project exceeds the JSON backup limit / 项目超过备份大小限制")
    return data


def restore(folder, name, data):
    key=project_id(name)
    terms,labels,trials,paused=_validate(data)
    path=folder/"learning.sqlite3"
    processing=folder/"processing.sqlite3"
    folder.mkdir(parents=True,exist_ok=True)
    if trials or paused:
        # Initialize the supported schema before the two-database transaction.
        with ProcessingHistory(processing,project=key,reader="windows-page-v1")._db(True):
            pass
    with closing(sqlite3.connect(path)) as db,db:
        linked=processing.is_file()
        if linked:
            db.execute("ATTACH DATABASE ? AS choices",(str(processing),))
        db.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            db.execute(statement)
        targets=["profiles","events"]+(["choices.trials","choices.paused"] if linked else [])
        if any(db.execute("SELECT 1 FROM "+table+" WHERE project=? LIMIT 1",(key,)).fetchone()
               for table in targets):
            raise ValueError("Choose an unused project name / 项目已存在，请换一个新名称")
        db.execute("INSERT INTO profiles(project,anchors,terms) VALUES(?, '[]', ?)",
                   (key,json.dumps(terms,ensure_ascii=False)))
        db.executemany("INSERT INTO events(project,id,raw,proposed,actual,source,cues) VALUES(?,?,?,?,?,?,?)",
                       [(key,i,r,r,a,s,c) for i,r,a,s,c in reversed(labels)])
        if linked:
            db.executemany("""INSERT INTO choices.trials
                (project,reader,mode,id,fingerprint,profile,chars,baseline,direct,prepared,created)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)""",[(key,*row) for row in trials])
            db.executemany("INSERT INTO choices.paused VALUES(?,?,?)",[(key,*row) for row in paused])
    return snapshot(path,key)
