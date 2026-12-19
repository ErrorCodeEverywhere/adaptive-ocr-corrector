"""Candidate-level checks independent of OCR runtimes, model files and network."""
from contextlib import closing
from dataclasses import fields
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0,str(SCRIPTS))
from adaptive_ocr import Corrector, Result, TextResult, __version__, review_english
from adaptive_ocr.database import snapshot
from adaptive_ocr.selftest import check_installation


class Contract(unittest.TestCase):
    def test_self_test_never_connects_to_disk(self):
        original = sqlite3.connect
        with patch("sqlite3.connect", wraps=original) as connect:
            result = check_installation()
        self.assertTrue(result["ok"])
        self.assertEqual(result["version"], __version__)
        self.assertTrue(connect.called)
        self.assertTrue(all(c.args[0] == ":memory:" for c in connect.call_args_list))

    def test_field_contract(self):
        self.assertTrue({"raw","text","status","candidates","occurrence_id"} <= {f.name for f in fields(Result)})
        self.assertTrue({"raw","text","edits"} <= {f.name for f in fields(TextResult)})
        with Corrector("contract") as c:
            fields_in = [{"raw":"FUN","context":"粉丝"}, {"raw":"FUN","context":"乐趣"},
                         {"raw":"FUN"}, {"raw":"FUN","context":"粉丝们玩得开心"}, {"raw":"HOM","protected":True}]
            rows = c.correct_many(fields_in)
        self.assertEqual([x.raw for x in rows],[f["raw"] for f in fields_in])
        self.assertEqual([(x.text,x.status) for x in rows],
                         [("FAN","suggestion"),("FUN","keep"),("FUN","keep"),("FUN","review"),("HOM","protected")])
        self.assertTrue(all(x.occurrence_id is None for x in rows))

    def test_review_english_offsets(self):
        text = "A ✓ here. The optional arqument is missing."
        result = review_english(text)
        self.assertEqual(result.raw, text)
        self.assertIn("argument",result.text)
        for f in result.findings:
            self.assertEqual(text[f.start:f.end], f.raw)

    def test_script_versions_and_offline_smoke(self):
        for name in ("context","english","image","layout","match_fields","active","project","document","joint","database","pipeline"):
            cmd=[sys.executable,"-I","-B",str(SCRIPTS/(name+".py"))]
            self.assertEqual(subprocess.check_output(cmd+["--version"]).decode().strip(), __version__)
        result=json.loads(subprocess.check_output([sys.executable,"-I","-B",str(SCRIPTS/"context.py"),"--self-test"]))
        self.assertEqual(result,check_installation())

    def test_self_test_refuses_write_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"absent.db"
            proc=subprocess.run([sys.executable,"-I","-B",str(SCRIPTS/"context.py"),"--self-test",
                                 "--project","demo","--db",str(path),"--save"],capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertFalse(path.exists())

    def test_json_contract_and_read_only_default(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/"absent.db"
            cmd=[sys.executable,"-I","-B",str(SCRIPTS/"context.py"),"-","--db",str(db),"--project","demo"]
            request={"fields":[{"id":"item","raw":"HOM","context":"火腿"}]}
            out=json.loads(subprocess.check_output(cmd,input=json.dumps(request).encode()))
            self.assertTrue({"project","saved","confirmed","scope","fields"}<=out.keys())
            r=out["fields"][0]
            self.assertTrue({"id","raw","value","status","candidates"}<=r.keys())
            self.assertEqual([r[x] for x in ("id","raw","value","status")],["item","HOM","HAM","suggestion"])
            self.assertFalse(out["saved"])
            self.assertFalse(db.exists())


class Snapshots(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.db=self.folder/"记录 #1.sqlite3"
        self.snap=self.folder/"versions"/"one.db"
        self.restored=self.folder/"restored.sqlite3"
        with Corrector("shop",self.db) as c:
            c.add_term("MINT",context=["herb"],variants=["MlNT"])
            c.correct("MISQ",occurrence_id="one")
            c.learn("MISQ","MISO",cues=["soybean"],source="user",occurrence_id="one")
            c.correct("CEN",occurrence_id="two")
        with Corrector("shop",self.db,engine="windows") as c:
            c.learn("CEN","CELL",cues=["size"],source="image")

    def test_full_snapshot_and_restore(self):
        before=hashlib.sha256(self.db.read_bytes()).hexdigest()
        result=snapshot(self.db,self.snap)
        self.assertEqual(result,{"scopes":2,"events":3,"confirmed":2,"pending":1})
        self.assertEqual(before,hashlib.sha256(self.db.read_bytes()).hexdigest())
        with Corrector("shop",self.db) as c:
            c.retract("one")
        self.assertEqual(snapshot(self.snap,self.restored),result)
        with Corrector("shop",self.restored) as c:
            self.assertEqual(c.correct("MISQ",context="soybean").text,"MISO")
            self.assertIn("MINT",c.inspect()["terms"])
            self.assertEqual(len(c.inspect()["pending"]),1)
        with Corrector("shop",self.restored,engine="windows") as c:
            self.assertEqual(c.inspect()["confirmed"],1)
        self.assertEqual(snapshot(self.db)["confirmed"],1)

    def test_committed_wal_state_only(self):
        with closing(sqlite3.connect(self.db)) as con:
            self.assertEqual(con.execute("PRAGMA journal_mode=WAL").fetchone()[0],"wal")
            con.execute("UPDATE events SET actual=NULL WHERE id='one'")
            con.commit()
            con.execute("DELETE FROM events")
            self.assertEqual(snapshot(self.db,self.snap)["events"],3)
            self.assertEqual(snapshot(self.snap)["confirmed"],1)
            con.rollback()

    def test_refuse_missing_and_foreign_files(self):
        missing=self.folder/"missing.db"
        self.assertRaises(FileNotFoundError,snapshot,missing,self.restored)
        self.assertFalse(missing.exists())
        with closing(sqlite3.connect(missing)) as db:
            db.execute("CREATE TABLE unrelated(id TEXT)")
        self.assertRaises(ValueError,snapshot,missing,self.restored)
        corrupt=self.folder/"bad.db"
        corrupt.write_bytes(b"damaged"*40)
        self.assertRaises(sqlite3.DatabaseError,snapshot,corrupt,self.restored)
        self.assertFalse(self.restored.exists())

    def test_no_overwrite_or_redirect(self):
        self.assertRaises(FileExistsError,snapshot,self.db,self.db)
        self.restored.write_bytes(b"keep")
        self.assertRaises(FileExistsError,snapshot,self.db,self.restored)
        self.assertEqual(self.restored.read_bytes(),b"keep")
        self.snap.parent.mkdir()
        Path(str(self.snap)+"-wal").touch()
        self.assertRaises(FileExistsError,snapshot,self.db,self.snap)
        self.assertFalse(self.snap.exists())

    def test_failure_does_not_publish_partial_file(self):
        from adaptive_ocr import database
        real=database._check
        def fail_second(db):
            if fail_second.first:
                fail_second.first=False
                return real(db)
            raise ValueError("simulated destination check failure")
        fail_second.first=True
        with patch.object(database,"_check",side_effect=fail_second):
            self.assertRaises(ValueError,snapshot,self.db,self.restored)
        self.assertFalse(self.restored.exists())
        self.assertEqual(snapshot(self.db)["events"],3)

    def test_cli_does_not_display_labels(self):
        cmd=[sys.executable,"-I","-B",str(SCRIPTS/"database.py")]
        for parts in (("backup",self.db,self.snap),("restore",self.snap,self.restored),("check",self.restored)):
            output=subprocess.check_output(cmd+list(map(str,parts)))
            self.assertNotIn(b"soybean",output)
            self.assertNotIn(b"MISQ",output)
            self.assertEqual(json.loads(output)["confirmed"],2)
        failed=subprocess.run(cmd+["restore",str(self.snap),str(self.db)],capture_output=True)
        self.assertEqual(failed.returncode,2)
        self.assertNotIn(b"Traceback",failed.stderr)


class InstallerEncoding(unittest.TestCase):
    def test_non_ascii_checkout_and_captured_output(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"试用 folder"
            root.mkdir()
            script = root/"install_local.py"
            shutil.copyfile(ROOT/"install_local.py", script)
            # Simulate a legacy redirected terminal. No package install or network.
            program = """
import runpy, sys
from unittest.mock import patch
sys.stdout.reconfigure(encoding='cp1252')
sys.stderr.reconfigure(encoding='cp1252')
sys.argv = sys.argv[1:]
with patch('venv.EnvBuilder.create'), patch('subprocess.run') as runner:
    runpy.run_path(sys.argv[0], run_name='__main__')
    assert runner.call_count >= 3
    for call in runner.call_args_list:
        args = call.args[0]
        assert args[args.index('-X')+1] == 'utf8'
"""
            stdout = subprocess.check_output([sys.executable, "-I", "-B", "-c",program,str(script)])
            self.assertIn("试用 folder",stdout.decode("utf-8"))
