"""Optional recognition evidence and independent project/engine histories."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import Corrector, run, tesseract_confidence
from adaptive_ocr.engine import affected


class EngineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "data.sqlite3"
        self.model = Corrector("papers", self.path, engine="tess")
        self.addCleanup(self.model.close)
        self.model.add_term("cell", context=["size"], variants=["cen"])

    def check(self, **kwargs):
        return self.model.correct("cen", context="size", **kwargs)

    def test_hold_preserves_proposal_and_original(self):
        self.assertEqual(self.check().text, "cell")
        row = self.check(ocr_confidence=.9)
        self.assertEqual((row.text, row.status, row.basis, row.confidence),
                         ("cen", "review", "ocr-veto", None))
        self.assertEqual(row.ocr_evidence["proposed"], "cell")
        self.assertEqual(row.ocr_evidence["proposed_basis"], "variant")
        self.assertEqual(self.check(ocr_confidence=.899).text, "cell")
        self.assertIsNone(self.check().ocr_evidence)

    def test_only_affected_characters_vote(self):
        self.assertEqual(self.check(char_confidences=[0, None, .95]).text, "cen")
        row = self.check(ocr_confidence=.99, char_confidences=[1, 1, .1])
        self.assertEqual((row.text, row.ocr_evidence["indices"]), ("cell", [2]))
        self.assertEqual(row.ocr_evidence["action"], "unchanged")
        self.assertEqual(self.check(char_confidences=[1, 1, None]), self.check())
        self.assertEqual(affected("urge", "large"), [0])
        self.assertEqual(affected("ace", "abce"), [0, 1])
        self.assertEqual(affected("case", "cases"), [3])
        self.assertEqual(affected("气温计", "温计"), [0])

    def test_urge_has_no_special_case(self):
        self.model.add_term("large", context=["sudden"], variants=["urge"])
        self.assertEqual(self.model.correct("urge", context="a sudden to leave").text, "large")
        row = self.model.correct("urge", context="a sudden to leave", ocr_confidence=.95,
                                 char_confidences=[.99] * 4)
        self.assertEqual((row.text, row.status, row.ocr_evidence["proposed"]),
                         ("urge", "review", "large"))

    def test_normalization_and_invalid_inputs(self):
        self.assertEqual([tesseract_confidence(s) for s in (-1, None, 0, 95, 100)],
                         [None, None, 0, .95, 1])
        for s in [True, 101, -2, "1", float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                tesseract_confidence(s)
        for s in [True, 95, -1, "1", float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                self.check(ocr_confidence=s)
        for s in [[], [1], [1, 2, 3], [True, 0, 0], "123", [1, .2, float("nan")]]:
            with self.assertRaises(ValueError):
                self.check(char_confidences=s)

    def test_batch_is_atomic_and_protection_wins(self):
        fields = [{"id": "one", "raw": "cen", "context": "size", "ocr_confidence": 1},
                  {"id": "two", "raw": "cen", "context": "size", "ocr_confidence": -1}]
        with self.assertRaises(ValueError):
            self.model.correct_many(fields, record=True)
        self.assertEqual(self.model.inspect()["pending"], [])
        fields[1].update(protected=True, ocr_confidence=.01)
        out = self.model.correct_many(fields, record=True)
        self.assertEqual([r.status for r in out], ["review", "protected"])
        info = self.model.inspect()
        self.assertEqual(info["confirmed"], 0)
        self.assertEqual(info["pending"], [dict(id="one", raw="cen", proposed="cen")])

    def test_passage_alignment(self):
        text = "(cen) size, cen size."
        token = dict(start=1, raw="cen", char_confidences=[0, 0, 1])
        result = self.model.correct_text(text, ocr_tokens=[token], min_confidence="low")
        self.assertEqual(result.text, "(cen) size, cell size.")
        self.assertEqual(result.edits[0]["ocr_evidence"]["action"], "hold")
        self.assertFalse(result.edits[0]["applied"])
        for entries in [[token, token], [dict(token, start=True)], [dict(token, start=0)],
                        [dict(token, raw="cell")], [dict(token, other=1)]]:
            with self.assertRaises(ValueError):
                self.model.correct_text(text, ocr_tokens=entries)

    def test_whitespace_is_separate(self):
        out = self.model.correct_text("cellsize", phrases=["cell size"],
                                      ocr_tokens=[dict(start=0, raw="cellsize", ocr_confidence=1)])
        self.assertEqual(out.text, "cell size")
        self.assertNotIn("ocr_evidence", out.edits[0])

    def test_scores_cannot_invent_feedback_or_candidates(self):
        self.assertEqual(self.model.correct("unknown", ocr_confidence=0).status, "review")
        self.assertEqual(self.model.correct("cen", ocr_confidence=0).status, "review")
        self.assertEqual(self.model.correct("cell", ocr_confidence=0).status, "keep")
        self.assertEqual(self.model.inspect()["confirmed"], 0)

    def test_weak_reading_is_one_point(self):
        self.model.add_term("tunnel", context=["passage"])
        for raw, actual in [("modd", "model"), ("travd", "travel"), ("levd", "level")]:
            self.model.learn(raw, actual, cues=["sign"], source="user")
        def score(**params):
            return self.model.correct("tunnd", context="mountain", **params)
        self.assertEqual(score().status, "review")
        self.assertEqual(score(ocr_confidence=.351).status, "review")
        row = score(ocr_confidence=.35)
        self.assertEqual(row.text, "tunnel")
        self.assertEqual(row.candidates[0]["ranking"]["points"]["ocr"], 1)
        self.assertEqual(score(ocr_confidence=.1, char_confidences=[1]*5).status, "review")
        self.assertEqual(self.model.correct("tunnd", context="mountain route",
                                            ocr_confidence=1).basis, "ocr-veto")
        with Corrector("papers", self.path, engine="tess", adaptive=False) as off:
            self.assertEqual(off.correct("tunnd", context="mountain", ocr_confidence=0).status, "review")
        self.model.learn("tunnd", "tunnd", cues=["mountain"], source="user")
        self.assertEqual(score(ocr_confidence=.1).text, "tunnd")

    def test_scopes_and_retraction(self):
        with Corrector("papers", self.path) as legacy, Corrector("papers", self.path, engine="other") as b:
            for model, target in [(self.model, "cell"), (b, "cent"), (legacy, "cen")]:
                model.correct("cen", context="size", occurrence_id="one", ocr_confidence=1)
                model.learn("cen", target, cues=["size"], source="user", occurrence_id="one")
            for model, actual in [(self.model, "cell"), (b, "cent"), (legacy, "cen")]:
                self.assertEqual(model.inspect()["feedback"][0]["actual"], actual)
            self.assertNotIn("cell", b.inspect()["terms"])
            self.assertNotIn("engine", legacy.inspect())
            self.assertEqual(b.correct("cen", context="size").text, "cent")
            self.model.retract("one")
            self.assertEqual(self.model.inspect()["confirmed"], 0)
            self.assertEqual(b.inspect()["confirmed"], 1)
            self.assertEqual(legacy.inspect()["confirmed"], 1)
        with Corrector("papers", self.path, engine="other") as again:
            self.assertEqual(again.inspect()["engine"], "other")
            self.assertEqual(again.inspect()["confirmed"], 1)

    def test_no_implicit_engine_or_cross_project_inference(self):
        run({"anchors": ["paperwork"]}, self.path, "papers", True, engine="tess")
        self.assertIsNone(run({"project_context": "paperwork"}, self.path)["project"])
        self.assertNotIn("cell", run({}, self.path, "another", inspect=True, engine="tess")["terms"])
        for key, engine in [(None, "tess"), ("papers@tess", None), ("papers", "a@b"), ("papers", "")]:
            with self.assertRaises(ValueError):
                run({}, self.path, key, engine=engine)
        with self.assertRaises(ValueError):
            run({"engine": "tess"}, self.path, "papers")

    def test_titles_with_high_score(self):
        examples = ROOT / "examples"
        for file in ["titles", "titles-feedback"]:
            data = json.loads((examples / (file + ".json")).read_text(encoding="utf8"))
            run(data, self.path, "shop", True, engine="scan")
        with Corrector("shop", self.path, engine="scan") as model:
            names = ["Cedar Studio 丝巾", "Cedar Studio 帽子", "Alder Studio 丝巾", "Alder Studio 帽子"]
            row = model.correct("Alder Studio 丝中", titles=names, ocr_confidence=.99)
            self.assertEqual(row.ocr_evidence["proposed"], names[2])
            self.assertEqual(row.status, "review")

    def test_cli(self):
        args = [sys.executable, "-I", "-B", str(SCRIPTS / "context.py"), "-", "--db", str(self.path),
                "--engine", "tess"]
        data = json.dumps({"fields": [dict(id="one", raw="cen", context="size", ocr_confidence=.95)]})
        self.assertNotEqual(subprocess.run(args, input=data.encode(), capture_output=True).returncode, 0)
        report = json.loads(subprocess.check_output(args + ["--project", "papers"], input=data.encode()))
        self.assertEqual((report["engine"], report["project"]), ("tess", "papers"))
        self.assertEqual(report["fields"][0]["basis"], "ocr-veto")
