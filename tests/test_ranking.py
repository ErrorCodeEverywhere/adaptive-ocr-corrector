"""Check the extra pass, attribution, abstentions, and compatibility switch."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import Corrector, run
from adaptive_ocr.ranking import rank_unresolved


class Ranking(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "scores.db"
        self.m = Corrector("demo", self.db)
        self.addCleanup(self.m.close)
        self.m.add_term("tunnel", context=["passage"])
        self.ids = [self.m.learn(raw, actual, cues=["sign"], source="user") for raw, actual in
                    [("modd", "model"), ("travd", "travel"), ("levd", "level")]]
        self.data = {"fields": [{"id": "one", "raw": "tunnd", "context": "mountain route"}]}

    def check_word(self, cue="mountain route"):
        return self.m.correct("tunnd", context=cue)

    def test_explanation_and_switch(self):
        result = self.check_word()
        self.assertEqual((result.text, result.basis, result.confidence), ("tunnel", "adaptive", "low"))
        evidence = result.candidates[0]["ranking"]
        self.assertEqual(evidence["score"], sum(evidence["points"].values()))
        self.assertEqual(evidence["decision"], "suggest")
        self.assertEqual(self.m.inspect()["pending"], [])
        with Corrector("demo", self.db, adaptive=False) as old:
            self.assertEqual(old.correct("tunnd", context="mountain route").status, "review")
        self.assertEqual(run(self.data, self.db, "demo", adaptive=False)["fields"][0]["status"],
                         "review")
        with self.assertRaises(ValueError):
            Corrector("demo", adaptive="no")
        with self.assertRaises(ValueError):
            run(self.data, self.db, "demo", adaptive=1)

    def test_lack_of_context_and_exclusions(self):
        for cue in ["", "the and", "mountain", "mountain mountain"]:
            self.assertEqual(self.check_word(cue).status, "review")
        self.m.add_term("tunnel", context=["passage"], exclude=["mountain"])
        self.assertEqual(self.check_word().status, "review")

    def test_direct_evidence_and_protected_tokens_win(self):
        self.assertEqual(self.check_word("passage").basis, "learned-span")
        self.assertEqual(self.m.correct("tunnd", context="mountain route", protected=True).status,
                         "protected")
        self.assertEqual(self.m.correct("tunnd", context="mountain route",
                                        titles=["A Test Label"]).status, "review")
        self.m.add_term("tunnd", context=["identity"])
        self.assertEqual(self.check_word().text, "tunnd")

    def test_retraction_removes_support(self):
        self.assertEqual(self.check_word().text, "tunnel")
        self.m.retract(self.ids[0])
        self.assertEqual(self.check_word().status, "review")

    def test_conflicting_and_negative_confirmations_block_transfer(self):
        key = self.m.learn("tunnd", "tuned", cues=["sound"], source="image")
        self.assertEqual(self.check_word().status, "review")
        self.m.learn("tunnd", "tunnd", cues=["sound"], source="image", occurrence_id=key)
        self.assertEqual(self.check_word().text, "tunnd")

    def test_closer_alternative_even_without_learned_shape(self):
        self.m.add_term("tuned", context=["sound"])
        result = self.check_word()
        self.assertEqual(result.status, "review")
        ranking = result.candidates[0]["ranking"]
        self.assertEqual(ranking["decision"], "closer-spelling")
        self.assertIn("tuned", ranking["closer"])

    def test_no_forced_correction_for_declared_variant(self):
        self.m.add_term("marker", context=["drawing"], variants=["morker"])
        self.assertEqual(self.m.correct("morker", context="mountain route").status, "review")

    def test_low_confidence_edits_remain_pending_in_prose(self):
        text = "mountain route tunnd"
        result = self.m.correct_text(text)
        self.assertEqual(result.text, text)
        self.assertEqual(result.edits[0]["basis"], "adaptive")
        self.assertFalse(result.edits[0]["applied"])
        self.assertEqual(self.m.correct_text(text, min_confidence="low").text,
                         "mountain route tunnel")

    def test_unscored_competitor_stays_unresolved(self):
        self.m.add_term("tundra", context=["cold"], variants=["tunnd"])
        row = self.check_word()
        self.assertEqual(row.status, "review")
        self.assertEqual(row.candidates[0]["ranking"]["decision"], "unresolved-alternative")

    def test_close_competition_and_clear_lead(self):
        # Exercise the decision independently of glyph generation.
        from adaptive_ocr.transfer import Transfer
        terms = {w: {"cues": ["north", "east"]} for w in ["tunnel", "tunned"]}
        state = Transfer(terms, [])
        state.by_shape["tunnd"] = {"tunnel": 4, "tunned": 3}
        def choose():
            row = dict(raw="tunnd", value="tunnd", status="review",
                       candidates=[dict(word=w, matched=[], excluded_by=[]) for w in terms])
            rank_unresolved(row, "mountain route", terms, state)
            return row
        result = choose()
        self.assertEqual(result["status"], "review")
        self.assertEqual(result["candidates"][0]["ranking"]["decision"], "small-margin")
        state.repeats["tunnd", "tunnel"] = {frozenset(["entry"]), frozenset(["exit"])}
        result = choose()
        self.assertEqual(result["value"], "tunnel")
        self.assertGreaterEqual(result["candidates"][0]["ranking"]["lead"], 3)

    def test_standalone_cli_matches_library(self):
        cmd = [sys.executable, "-I", "-B", str(SCRIPTS / "context.py"), "-", "--project",
               "demo", "--db", str(self.db)]
        def invoke(*options):
            return json.loads(subprocess.check_output(
                cmd + list(options), input=json.dumps(self.data).encode()))["fields"][0]
        self.assertEqual(invoke()["value"], "tunnel")
        self.assertEqual(invoke("--no-adaptive")["status"], "review")
