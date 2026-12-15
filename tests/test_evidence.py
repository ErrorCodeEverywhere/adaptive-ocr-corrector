"""Checks for opt-in project feedback and transfer to other words."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import ProjectContext


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "memory.db"
        self.model = ProjectContext("preview", self.db, engine="one")
        self.addCleanup(self.model.close)
        self.catalog = self.root / "terms.json"
        self.catalog.write_text(json.dumps([{"term": "dalmora", "cues": ["station", "western"]}]), "utf8")
        self.model.refresh(self.root, files=["terms.json"])
        self.query = "station dalrnora western"
        self.first = self.learn("firnwood", "fimwood")
        self.second = self.learn("surnport", "sumport")

    def learn(self, raw, target):
        return self.model.learn(raw, target, cues=["station"], source="image")

    def check_text(self, text=None, transfer=True, **kwargs):
        return self.model.review(text or self.query, contextual=True,
                                 active_transfer=transfer, language="en", **kwargs)

    def test_transfer_requires_two_other_words(self):
        result = self.check_text()
        self.assertEqual(result.project_text, "station dalmora western")
        self.assertEqual(result.edits[0].basis, "context-transfer")
        self.assertEqual(result.edits[0].cues, ("station", "western"))
        self.assertEqual(self.check_text(transfer=False).edits, ())
        self.model.retract(self.second)
        self.learn("firnwood", "fimwood")
        self.assertFalse(self.check_text().edits)

    def test_missing_context_and_unknown_target(self):
        for line in ["station dalrnora", "station dalrnora\nwestern", "station dalrnora. western"]:
            r = self.check_text(line)
            self.assertEqual(r.conflicts[0]["reason"], "weak-context")
            self.assertEqual(r.text, line)
        self.assertFalse(self.check_text("station latrnora western").edits)

    def test_protection(self):
        self.assertFalse(self.check_text(protected_spans=[(8, 16)]).edits)
        for word in ("DALRNORA", "Dalrnora", "dalrnora.txt", "dalrnora_02", "a/dalrnora"):
            self.assertFalse(self.check_text("station " + word + " western").edits)

    def test_keep_matches_only_local_context(self):
        event = self.model.keep("dalrnora", cues=["coastal"], source="image")
        self.assertEqual(self.check_text("coastal " + self.query).text, "coastal " + self.query)
        self.assertTrue(self.check_text("coastal\n" + self.query).edits)
        self.assertTrue(self.check_text("coastally " + self.query).edits)
        with ProjectContext("preview", self.db, engine="one") as other:
            self.assertFalse(other.review("coastal " + self.query, contextual=True, active_transfer=True).edits)
            other.retract(event)
        self.assertTrue(self.check_text("coastal " + self.query).edits)
        self.assertEqual(self.model.describe()["confirmed"], 2)

    def test_isolation(self):
        for name, engine in (("other", "one"), ("preview", "two")):
            with ProjectContext(name, self.db, engine=engine) as other:
                other.refresh(self.root, files=["terms.json"])
                self.assertFalse(other.review(self.query, contextual=True, active_transfer=True).edits)

    def test_conflicting_feedback(self):
        self.learn("dalrnora", "dalmora")
        self.assertEqual(self.check_text().edits[0].basis, "context-repeat")
        self.learn("dalrnora", "dalnora")
        self.assertEqual(self.check_text().conflicts[0]["reason"], "conflicting-confirmations")
        self.assertEqual(self.check_text().text, self.query)

    def test_guard_and_context_are_alternatives(self):
        with self.assertRaises(ValueError):
            self.check_text(guarded=True)
        for raw in ["a", "doc.txt", "name01", "x" * 41]:
            with self.assertRaises(ValueError):
                self.model.keep(raw, cues=["coastal"], source="image")

    def test_skill_command(self):
        cmd = [sys.executable, "-I", "-B", str(SCRIPTS / "project.py"), "-", "--project", "preview",
               "--engine", "one", "--save-db", str(self.db), "--root", str(self.root),
               "--source", "terms.json", "--contextual", "--active-transfer"]
        value = subprocess.check_output(cmd, input=self.query.encode())
        self.assertEqual(json.loads(value)["result"]["project_text"], "station dalmora western")
