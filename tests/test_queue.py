"""Strict review queue. A high rank never confirms a word."""
from dataclasses import replace
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/"skills/ocr-context-corrector/scripts"
sys.path.insert(0,str(SCRIPTS))
from adaptive_ocr import ProjectContext


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root/"private.db"
        self.model = ProjectContext("trial", self.db, engine="one")
        self.addCleanup(self.model.close)
        self.event = self.model.learn("dalrnora", "dalmora", cues=["station"], source="image")
        self.records = [dict(id="a", text="station dalrnora inland"),
                        dict(id="b", text="station dalrnora western"),
                        dict(id="c", text="station dalmora western")]

    def queue(self, records=None, **kw):
        return self.model.rank_conflicts(self.records if records is None else records, **kw)

    def test_independent_evidence_and_offsets(self):
        a,b = self.queue()
        self.assertEqual((a.record_id, a.start, a.end, a.proposed), ("b", 8, 16, "dalmora"))
        self.assertIn("same-context-alternative", a.reasons)
        self.assertNotIn("same-context-alternative", b.reasons)
        self.assertGreater(a.priority,b.priority)
        self.assertNotEqual(a.id,b.id)
        self.assertEqual(a.cues, ("station","western"))
        self.assertEqual(self.queue(reversed(self.records)), (a,b))
        self.assertEqual(self.queue(limit=1), (a,))
        self.assertEqual(self.queue(limit=0), ())
        self.assertEqual(self.model.describe()["confirmed"], 1)
        for row in self.records:
            self.assertEqual(self.model.review(row["text"],precision=True).project_text,row["text"])

    def test_protected_text_cannot_support_a_rank(self):
        records=self.records[:2]+[dict(self.records[2],protected_spans=[(8,15)])]
        self.assertFalse(any("same-context-alternative" in x.reasons for x in self.queue(records)))
        records[0]=dict(records[0],protected_spans=[(8,16)])
        item, = self.queue(records)
        self.assertEqual(item.record_id,"b")

    def test_same_record_is_not_external_support(self):
        a, = self.queue([dict(id="single",text="station dalrnora western\nstation dalmora western")])
        self.assertNotIn("same-context-alternative",a.reasons)

    def test_same_word_multiple_offsets(self):
        rows=[dict(id="one",text="station dalrnora western\nstation dalrnora inland")]
        a,b=self.queue(rows)
        self.assertNotEqual(a.id,b.id)
        self.assertEqual(a.occurrences,2)
        self.assertNotEqual(a.start,b.start)

    def test_confirm_reopen_and_retract(self):
        first=self.queue()[0]
        with self.assertRaises(ValueError):
            self.model.confirm(replace(first,record_id="different"),first.raw,source="user")
        self.assertEqual(self.model.confirm(first,"dalmora",source="user"),first.id)
        with ProjectContext("trial", self.db, engine="one") as other:
            self.assertNotIn(first.id, [x.id for x in other.rank_conflicts(self.records)])
            other.retract(first.id)
        self.assertEqual(self.queue()[0],first)

    def test_choice_and_scope(self):
        self.model.learn("dalrnora","dalnora",cues=["station"],source="image")
        self.assertTrue(all(x.proposed is None for x in self.queue()))
        for project, engine in [("trial","two"),("other","one")]:
            with ProjectContext(project,self.db,engine=engine) as other:
                self.assertEqual(other.rank_conflicts(self.records), ())

    def test_validation(self):
        for limit in (True,-1,1.5,None):
            with self.assertRaises(ValueError):
                self.queue(limit=limit)
        for records in ([self.records[0]]*2,[dict(id="a",text="ok",answer="secret")],
                        [dict(id="a",text="ok",protected_spans="no")], [None]):
            with self.assertRaises(ValueError):
                self.queue(records)

    def test_skill_command(self):
        args=[sys.executable,"-I","-B",str(SCRIPTS/"active.py"),"-","--project","trial",
              "--engine","one","--db",str(self.db),"--conflicts","--limit","1"]
        def call(extra):
            return json.loads(subprocess.check_output(args+extra,input=json.dumps(self.records).encode()))
        item,=call([])
        self.assertEqual(item["id"],self.queue()[0].id)
        saved=call(["--confirm",item["id"],"--actual","dalmora","--verified-by","user"])
        self.assertEqual(saved["confirmed"],item["id"])
        self.assertNotEqual(call([])[0]["id"],item["id"])
