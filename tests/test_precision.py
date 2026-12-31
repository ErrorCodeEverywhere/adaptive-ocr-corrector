"""Regression tests for name collisions and flattened lines."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import ProjectContext


class PrecisionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "trial.db"
        self.model = ProjectContext("trial", self.db, engine="one")
        self.addCleanup(self.model.close)
        self.catalog = self.root / "catalog.json"
        self.catalog.write_text(json.dumps([{"term": "dalmora", "cues": ["station", "western"]}]), "utf8")
        self.model.refresh(self.root, files=["catalog.json"])
        for raw, actual in [("firnwood", "fimwood"), ("surnport", "sumport")]:
            self.model.learn(raw, actual, cues=["station"], source="image")

    def review(self, text, **options):
        return self.model.review(text, precision=True, active_transfer=True, language="en", **options)

    def test_strong_transfer_in_either_order(self):
        for line in ("station dalrnora western", "western dalrnora station"):
            result = self.review(line)
            self.assertEqual(result.text, line.replace("dalrnora", "dalmora"))
            self.assertEqual(result.edits[0].cues, ("station", "western"))
            self.assertEqual(result.edits[0].basis, "context-transfer")

    def test_flattened_rows_do_not_borrow_a_location(self):
        line = "station dalrnora inland module canopy western"
        self.assertTrue(self.model.review(line, contextual=True, active_transfer=True).edits)
        result = self.review(line)
        self.assertEqual(result.text, line)
        self.assertEqual(result.conflicts[0]["reason"], "nonlocal-transfer")
        self.assertEqual(result.conflicts[0]["candidates"], ("dalmora",))

    def test_single_repeated_cue_is_insufficient(self):
        for _ in range(3):
            self.model.learn("dalrnora", "dalmora", cues=["station"], source="image")
        wrong_place = "station dalrnora coastal"
        self.assertTrue(self.model.review(wrong_place, contextual=True).edits)
        result = self.review(wrong_place)
        self.assertEqual(result.text, wrong_place)
        self.assertEqual(result.conflicts[0]["reason"], "unconfirmed-repeat")
        self.assertEqual(self.review("station dalrnora western").edits[0].basis, "context-repeat")

    def test_confirmed_pair_and_retraction(self):
        self.model.forget_sources()
        line = "module dalrnora coastal"
        uid = self.model.learn("dalrnora", "dalmora", cues=["module", "coastal"], source="image")
        self.assertEqual(self.review(line).project_text, "module dalmora coastal")
        keep = self.model.keep("dalrnora", cues=["coastal"], source="image")
        self.assertEqual(self.review(line).text, line)
        self.model.retract(keep)
        self.assertTrue(self.review(line).edits)
        self.model.retract(uid)
        self.assertFalse(self.review(line).edits)

    def test_disjoint_events_cannot_form_a_pair(self):
        self.model.forget_sources()
        line = "module dalrnora coastal"
        for cue in ["module", "coastal"]:
            self.model.learn("dalrnora", "dalmora", cues=[cue], source="image")
        self.assertEqual(self.review(line).text, line)

    def test_no_implicit_crossing(self):
        for line in ("station dalrnora; western", "station dalrnora\nwestern",
                     "station dalrnora other western", "station western dalrnora",
                     "station dalrnora western.py", "station dalrnora western_2"):
            self.assertFalse(self.review(line).edits, line)
        self.assertFalse(self.review("station dalrnora western", protected_spans=[(16, 23)]).edits)

    def test_read_only_and_validation(self):
        self.assertRaises(ValueError, self.model.review, "test", precision="yes")
        self.assertRaises(ValueError, self.model.review, "test", precision=True, guarded=True)
        self.review("station dalrnora western")
        self.assertEqual(self.model.describe()["confirmed"], 2)

    def test_skill_cli(self):
        cmd = [sys.executable, "-I", "-B", str(SCRIPTS/"project.py"), "-", "--project", "trial",
               "--engine", "one", "--root", str(self.root), "--source", "catalog.json",
               "--save-db", str(self.db), "--precision", "--active-transfer"]
        out = json.loads(subprocess.check_output(cmd, input=b"station dalrnora western"))
        self.assertEqual(out["result"]["project_text"], "station dalmora western")
        bad = subprocess.run(cmd+["--guarded"], input=b"", capture_output=True)
        self.assertEqual(bad.returncode, 2)
