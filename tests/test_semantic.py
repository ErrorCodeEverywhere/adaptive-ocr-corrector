"""Offline unit tests for the optional semantic decision boundary."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import Corrector, LocalE5, run
from adaptive_ocr.semantic import FILES


class Scores:
    """Explicit scores isolate decision logic from a specific embedding runtime."""

    def __init__(self, **values):
        self.values = values
        self.calls = 0

    def best(self, context, profile):
        self.calls += 1
        word = max(profile, key=lambda term: self.values.get(term, 0))
        return self.values.get(word, 0), context[0], word


class Semantic(unittest.TestCase):
    def setUp(self):
        self.scorer = Scores(ship=0.65, shoe=0.40)
        self.model = Corrector("labels", semantic=self.scorer)
        self.addCleanup(self.model.close)
        self.model.add_term("boat", context=["ship"], variants=["boet"])
        self.model.add_term("boot", context=["shoe"], variants=["boet"])

    def test_optional_dependencies_not_imported_by_default(self):
        code = ("import sys;sys.path.insert(0,sys.argv[1]);import adaptive_ocr;"
                "assert not set(sys.modules).intersection({'onnxruntime','tokenizers','numpy'})")
        subprocess.run([sys.executable, "-I", "-B", "-c", code, str(SCRIPTS)], check=True)

    def test_review_only_without_semantics(self):
        with Corrector("labels") as model:
            model.add_term("boat", context=["ship"], variants=["boet"])
            self.assertEqual(model.correct("boet", context="lake").status, "review")

    def test_context_selects_one_of_two_existing_candidates(self):
        r = self.model.correct("boet", context="lake")
        self.assertEqual((r.raw, r.text, r.basis, r.confidence), ("boet", "boat", "semantic", "low"))
        self.assertEqual({c["word"] for c in r.candidates}, {"boat", "boot"})
        evidence = next(c["semantic"] for c in r.candidates if c["word"] == r.text)
        self.assertEqual(evidence, dict(cosine=0.65, margin=0.25, neighbor="lake", cue="ship"))
        self.scorer.values.update(ship=0.2, shoe=0.70)
        self.assertEqual(self.model.correct("boet", context="footwear").text, "boot")
        self.assertFalse(self.model.inspect()["pending"])

    def test_margin_and_absolute_score(self):
        for values in [dict(ship=0.64, shoe=0.62), dict(ship=0.21), dict(ship=0.62, boet=0.60)]:
            self.scorer.values = values
            self.assertEqual(self.model.correct("boet", context="lake").status, "review")

    def test_vectors_do_not_resolve_direct_conflicts(self):
        self.assertEqual(self.model.correct("boet", context="ship shoe").status, "review")
        self.assertEqual(self.model.correct("boet", context="shoe").text, "boot")
        self.assertEqual(self.model.correct("boet", context="").status, "review")
        self.assertEqual(self.model.correct("boet", context="the and").status, "review")
        self.assertEqual(self.model.correct("boet", context="lake", protected=True).status, "protected")
        self.assertEqual(self.model.correct("boet22", context="lake").status, "protected")
        self.assertEqual(self.model.correct("xxxx", context="lake").status, "review")
        self.assertEqual(self.model.correct("boet", context="lake", titles=["First Boat"]).text, "boet")
        self.assertEqual(self.scorer.calls, 0)

    def test_exclusion_and_negative_label(self):
        self.model.add_term("boat", context=["ship"], variants=["boet"], exclude=["pond"])
        self.assertEqual(self.model.correct("boet", context="pond").status, "review")
        key = self.model.learn("boet", "boet", cues=["code"], source="user")
        self.assertEqual(self.model.correct("boet", context="lake").text, "boet")
        self.model.retract(key)
        self.assertEqual(self.model.correct("boet", context="lake").text, "boat")

    def test_semantic_edits_are_deferred_by_default(self):
        raw = "a boet near lake"
        r = self.model.correct_text(raw)
        self.assertFalse(r.edits[0]["applied"])
        self.assertEqual(r.text, raw)
        self.assertEqual(r.edits[0]["confidence"], "low")
        self.assertEqual(self.model.correct_text(raw, min_confidence="low").text, "a boat near lake")

    def test_no_model_loading_from_document_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            with self.assertRaises(ValueError):
                run({"semantic_model": directory, "fields": []}, path / "a.db")
            for name in FILES:
                (path / name).write_bytes(b"invalid model")
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                LocalE5(path)

    def test_no_write_on_failed_inference(self):
        def broken(*args):
            raise RuntimeError("test failure")
        self.scorer.best = broken
        with self.assertRaises(RuntimeError):
            self.model.correct("boet", context="lake", occurrence_id="entry")
        self.assertFalse(self.model.inspect()["pending"])

    def test_run_and_python_api_match(self):
        with tempfile.TemporaryDirectory() as d:
            result = run({"terms":{"boat":{"variants":["boet"], "cues":["ship"]}},
                          "fields":[{"id":"one","raw":"boet","context":"lake"}]},
                         Path(d)/"new.sqlite3", semantic=self.scorer)
            self.assertEqual(result["fields"][0]["value"], "boat")
            self.assertFalse(result["saved"])
