"""Word transfer, evidence thresholds and conservative fallback."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "ocr-context-corrector" / "scripts"))
from adaptive_ocr import Corrector


class WordTransfer(unittest.TestCase):
    def setUp(self):
        self.ocr = Corrector("labels")
        self.addCleanup(self.ocr.close)

    def teach(self, raw, word, cue="example"):
        return self.ocr.learn(raw, word, cues=[cue], source="image")

    def test_merge_one_and_two_different_terms(self):
        self.ocr.add_term("towel", context=["cloth"])
        self.teach("modd", "model")
        self.teach("modd", "model", "other")
        self.assertEqual(self.ocr.correct("towd", context="cloth").status, "review")
        key = self.teach("travd", "travel")
        result = self.ocr.correct("towd", context="cloth")
        self.assertEqual((result.raw, result.text, result.basis), ("towd", "towel", "learned-span"))
        self.assertEqual(result.candidates[0]["distinct_terms"], 2)
        self.assertEqual(self.ocr.correct("towd").status, "review")
        self.assertEqual(self.ocr.correct("towd", context="table").status, "review")
        self.ocr.retract(key)
        self.assertEqual(self.ocr.inspect()["learned_spans"], [])
        self.assertEqual(self.ocr.correct("towd", context="cloth").status, "review")

    def test_split(self):
        self.ocr.add_term("tune", context=["music"])
        self.teach("daine", "dune")
        self.teach("laite", "lute")
        self.assertEqual(self.ocr.correct("taine", context="music").text, "tune")

    def test_anchored_omission(self):
        self.ocr.add_term("posted", context=["letter"])
        self.ocr.add_term("need", context=["letter"])
        self.teach("testd", "tested")
        self.teach("listd", "listed")
        self.assertEqual(self.ocr.correct("postd", context="letter").text, "posted")
        self.assertEqual(self.ocr.correct("ned", context="letter").text, "ned")

    def test_keep_existing_word_despite_transferred_rule(self):
        self.ocr.add_term("then", context=["later"])
        self.ocr.add_term("them", context=["iterations"])
        self.teach("iten", "item")
        self.teach("tean", "team")
        self.assertTrue(self.ocr.inspect()["learned_pairs"])
        self.assertEqual(self.ocr.correct("then", context="iterations").status, "keep")
        self.assertEqual(self.ocr.correct("FUN", context="歌迷").text, "FAN")

    def test_separate_project_cue_needs_three_targets(self):
        self.ocr.add_term("tunnel", context=["passage"])
        self.ocr.add_term("railway", context=["station"])
        self.teach("modd", "model")
        self.teach("travd", "travel")
        self.assertEqual(self.ocr.correct("tunnd", context="railway").status, "review")
        self.teach("towd", "towel")
        result = self.ocr.correct("tunnd", context="railway")
        self.assertEqual((result.text, result.basis), ("tunnel", "project-pattern"))
        self.assertEqual(self.ocr.correct("tunnd", context="railways").status, "review")
        self.assertEqual(self.ocr.correct("tunnd", context="railway", protected=True).status, "protected")
        self.ocr.add_term("tunnel", context=["passage"], exclude=["station"])
        self.assertEqual(self.ocr.correct("tunnd", context="railway station").status, "review")

    def test_repeats_need_distinct_cue_sets(self):
        self.ocr.add_term("botany", context=["plants"])
        self.teach("krest", "forest", "green")
        self.teach("krest", "forest", "green")
        self.assertEqual(self.ocr.correct("krest", context="botany").status, "review")
        key = self.teach("krest", "forest", "trees")
        self.assertEqual(self.ocr.correct("krest", context="botany").text, "forest")
        self.assertEqual(self.ocr.correct("krest", context="unknown").text, "krest")
        self.assertEqual(self.ocr.correct("krest").status, "review")
        self.ocr.retract(key)
        self.assertEqual(self.ocr.correct("krest", context="botany").status, "review")

    def test_conflicting_confirmations_block_fallback(self):
        self.ocr.add_term("botany", context=["plants"])
        self.teach("krest", "forest", "green")
        self.teach("krest", "forest", "trees")
        self.teach("krest", "crest", "summit")
        self.assertEqual(self.ocr.correct("krest", context="botany").status, "review")
        self.assertEqual(self.ocr.correct("krest", context="summit").text, "crest")

    def test_unverified_similarity_alone_is_not_enough(self):
        self.ocr.add_term("where", context=["study"])
        self.ocr.add_term("tracking", context=["animals"])
        self.assertEqual(self.ocr.correct("were", context="study").text, "were")
        self.assertEqual(self.ocr.correct("travving", context="animals").text, "travving")

    def test_missing_context_and_negative_feedback(self):
        self.ocr.add_term("towel", context=["cloth"])
        self.teach("modd", "model")
        self.teach("travd", "travel")
        self.teach("towd", "towd", "cloth")
        self.assertEqual(self.ocr.correct("towd", context="cloth").text, "towd")
        self.assertEqual(self.ocr.correct("towd", context="other").text, "towd")

    def test_title_mode_keeps_separate_boundaries(self):
        self.teach("modd", "model")
        self.teach("travd", "travel")
        self.ocr.add_term("towel", context=["cloth"])
        result = self.ocr.correct("towd", context="cloth", titles=["Cedar Studio towel"])
        self.assertEqual((result.status, result.text), ("review", "towd"))
