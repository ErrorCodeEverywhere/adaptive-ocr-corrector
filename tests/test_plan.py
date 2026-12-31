"""A cold-start review plan never writes its own answers."""
from pathlib import Path
import json, subprocess, sys, tempfile, unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import ProjectContext


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.model = ProjectContext("field", engine="one")
        self.addCleanup(self.model.close)
        self.records = json.loads((ROOT / "examples/active.json").read_bytes())

    def add_history(self):
        self.model.learn("dalrnora", "dalmora", cues=["station"], source="image")
        self.records.extend([dict(id="a", text="station dalrnora inland"),
                             dict(id="b", text="station dalrnora western")])

    def test_empty_project(self):
        self.assertFalse(self.model.rank_conflicts(self.records))
        items = self.model.plan_reviews(iter(self.records))
        self.assertEqual([x.id for x in items], [x.id for x in self.model.select_reviews(self.records)])
        self.assertTrue(items)
        self.assertTrue(all(x.reasons[0] == "discovery" for x in items))
        self.assertEqual(self.model.describe()["confirmed"], 0)

    def test_single_budget_conflicts_first(self):
        self.add_history()
        items = self.model.plan_reviews(self.records, limit=3)
        self.assertEqual([x.reasons[0] for x in items], ["precision","precision","discovery"])
        self.assertEqual([x.record_id for x in items[:2]], ["a","b"])
        self.assertEqual(self.model.plan_reviews(reversed(self.records), limit=1), items[:1])
        self.assertEqual(len({x.id for x in items}), 3)
        self.assertEqual(self.model.describe()["confirmed"], 1)

    def test_protection(self):
        self.add_history()
        protected = [dict(x, protected_spans=[(0,len(x["text"]))]) for x in self.records]
        self.assertFalse(self.model.plan_reviews(protected))

    def test_confirmation_and_retraction(self):
        self.add_history()
        before = self.model.plan_reviews(self.records)
        for x in (before[0],before[-1]):
            uid = self.model.confirm(x, x.raw, source="user")
            self.assertNotIn(uid, [v.id for v in self.model.plan_reviews(self.records)])
            self.model.retract(uid)
            self.assertEqual(self.model.plan_reviews(self.records), before)

    def test_limits(self):
        for n in (True, "3", -1, None):
            self.assertRaises(ValueError,self.model.plan_reviews,self.records,limit=n)
        self.assertEqual(self.model.plan_reviews(self.records,limit=0), ())
        self.assertEqual(self.model.plan_reviews([]), ())
        self.assertRaises(ValueError,self.model.plan_reviews,self.records*2)

    def test_cli(self):
        args = [sys.executable,"-I","-B",str(SCRIPTS/"active.py"),"-",
                "--project","field","--engine","one","--plan","--limit","1"]
        with tempfile.TemporaryDirectory() as tmp:
            args.extend(["--db",str(Path(tmp)/"memory.db")])
            def call(extra):
                return json.loads(subprocess.check_output(args+extra,input=json.dumps(self.records).encode()))
            x, = call([])
            self.assertEqual(x["reasons"][0],"discovery")
            self.assertEqual(call(["--confirm",x["id"],"--actual","empty","--verified-by","user"])["confirmed"],x["id"])
            self.assertNotEqual(x["id"],call([])[0]["id"])
            self.assertEqual(subprocess.run(args+["--conflicts"],input=b"[]",capture_output=True).returncode,2)
