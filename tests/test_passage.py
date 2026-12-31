"""Context evidence, original offsets and strict separation of fields."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import Corrector, TextResult, run


class PassageReview(unittest.TestCase):
    def setUp(self):
        self.ocr = Corrector("papers")
        self.addCleanup(self.ocr.close)
        self.ocr.add_term("cell", context=["size", "elasticity"], variants=["cen"])
        self.ocr.add_term("climate", context=["change"], exclude=["manual"])

    def test_multiple_changes_use_original_codepoint_offsets(self):
        raw = "🌿 cen size.  A study ofbirds. Cli-\r\nmate change."
        result = self.ocr.correct_text(raw, phrases=["of birds"])
        self.assertIsInstance(result, TextResult)
        self.assertEqual(result.raw, raw)
        self.assertEqual(result.text, "🌿 cell size.  A study of birds. Climate change.")
        self.assertEqual([e["basis"] for e in result.edits], ["variant", "split", "line-wrap"])
        for edit in result.edits:
            self.assertEqual(raw[edit["start"]:edit["end"]], edit["raw"])
        self.assertFalse(self.ocr.inspect()["pending"])

    def test_protected_span_includes_boundaries(self):
        raw = "cen size; cen size"
        result = self.ocr.correct_text(raw, protected_spans=[(10, 12)])
        self.assertEqual(result.text, "cell size; cen size")
        raw = "cli mate change"
        self.assertEqual(self.ocr.correct_text(raw, protected_spans=[(3, 4)]).text, raw)
        for spans in [((2, 90),), ((True, 3),), ((4, 4),), ((5, 1),)]:
            with self.assertRaises(ValueError):
                self.ocr.correct_text(raw, protected_spans=spans)

    def test_no_cross_cell_evidence(self):
        for raw in ["cen\tsize", "cen  size", "cen\nsize", "cen 301 size",
                    "cli\tmate change", "cli  mate change", "cli\nmate change",
                    "cen@example.com size", "id_cen size", "A/cli mate change"]:
            self.assertEqual(self.ocr.correct_text(raw, min_confidence="low").text, raw)

    def test_preserve_legitimate_hyphens_and_existing_phrases(self):
        self.assertEqual(self.ocr.correct_text("cli mate change").text, "climate change")
        self.assertEqual(self.ocr.correct_text("cli mate change", phrases=["cli mate"]).text,
                         "cli mate change")
        self.ocr.add_term("cli-mate", context=["name"])
        self.assertEqual(self.ocr.correct_text("cli-\nmate change").text, "cli-\nmate change")
        self.assertEqual(self.ocr.correct_text("cli-mate change").text, "cli-mate change")

    def test_deferred_wrap_and_rejection(self):
        raw = "cli-\nmate"
        result = self.ocr.correct_text(raw)
        self.assertFalse(result.edits[0]["applied"])
        self.assertEqual(result.text, raw)
        self.assertEqual(self.ocr.correct_text(raw, min_confidence="low").text, "climate")
        raw = "manual cli-\nmate change"
        self.assertEqual(self.ocr.correct_text(raw, min_confidence="low").text, raw)

    def test_no_forced_partition(self):
        for raw, phrases in [("nowhere", ["no where", "now here"]),
                             ("climate", ["cli mate"]), ("CEN42", ["ce n"])]:
            self.assertEqual(self.ocr.correct_text(raw, phrases=phrases).text, raw)
        for phrases in [["new york city"], ["foo_ bar"], ["one"]]:
            with self.assertRaises(ValueError):
                self.ocr.correct_text("newyorkcity", phrases=phrases)

    def test_confidence_changes_with_evidence(self):
        self.assertIsNone(self.ocr.correct("cen").confidence)
        self.assertEqual(self.ocr.correct("cen", context="size").confidence, "medium")
        self.assertEqual(self.ocr.correct("cen", context="elasticity size").confidence, "high")
        self.assertEqual(self.ocr.correct_text("cen size", min_confidence="high").text, "cen size")
        key = self.ocr.learn("cen", "cell", source="image", cues=["size"])
        self.assertEqual(self.ocr.correct_text("cen size", min_confidence="high").text, "cell size")
        self.ocr.retract(key)
        self.assertEqual(self.ocr.correct("cen", context="size").confidence, "medium")
        with self.assertRaises(ValueError):
            self.ocr.correct_text("cen size", min_confidence="always")

    def test_alias_is_a_cue_not_a_replacement(self):
        self.ocr.add_term("size", context=["length"], aliases=["dimension", "尺寸"])
        for cue in ["dimension", "尺寸"]:
            r = self.ocr.correct("cen", context=cue)
            self.assertEqual((r.text, r.basis, r.confidence), ("cell", "alias", "low"))
        self.assertEqual(self.ocr.correct("cen", context="dimensional").status, "review")
        self.assertEqual(self.ocr.correct("dimension", context="length").text, "dimension")
        self.ocr.add_term("width", context=["length"], aliases=["dimension"])
        self.assertEqual(self.ocr.correct("cen", context="dimension").status, "review")

    def test_semantic_link_needs_two_independent_cues_and_observed_shape(self):
        self.ocr.add_term("forest", context=["canopy", "trees"])
        self.ocr.add_term("woods", context=["canopy", "trees"])
        self.assertEqual(self.ocr.correct("krest", context="woods").text, "krest")
        key = self.ocr.learn("krest", "forest", cues=["canopy"], source="user")
        row = self.ocr.correct("krest", context="woods")
        self.assertEqual((row.basis, row.confidence, row.text), ("shared-cues", "low", "forest"))
        self.assertEqual(row.candidates[0]["shared"], ["canopy", "trees"])
        self.ocr.add_term("woods", context=["canopy"])
        self.assertEqual(self.ocr.correct("krest", context="woods").status, "review")
        self.ocr.retract(key)
        self.assertEqual(self.ocr.inspect()["confirmed"], 0)

    def test_damaged_token_requires_anchors_and_cue(self):
        self.ocr.add_term("effects", context=["rain"])
        self.assertEqual(self.ocr.correct("eff«ts", context="rain").text, "effects")
        self.assertEqual(self.ocr.correct_text("eff«ts rain").text, "eff«ts rain")
        self.assertEqual(self.ocr.correct_text("eff«ts rain", min_confidence="low").text,
                         "effects rain")
        self.assertEqual(self.ocr.correct("eff«ts", context="other").status, "review")
        self.ocr.add_term("efforts", context=["rain"])
        self.assertEqual(self.ocr.correct("eff«ts", context="rain").status, "review")

    def test_passages_never_persist_on_auto(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "private.sqlite3"
            (db.parent / "preferences.json").write_text('{"learning":true}', encoding="utf8")
            cmd = [sys.executable, "-I", "-B", str(SCRIPTS / "context.py"), "-", "--auto",
                   "--project", "papers", "--db", str(db)]
            data = {"text": "ofbirds.", "phrases": ["of birds"]}
            output = json.loads(subprocess.check_output(cmd, input=json.dumps(data).encode()))
            self.assertFalse(output["saved"])
            self.assertEqual(output["passage"]["text"], "of birds.")
            with self.assertRaises(ValueError):
                run(data, db, "papers", save=True)
            self.assertFalse(db.exists())

    def test_empty_and_mixed_inputs(self):
        self.assertEqual(self.ocr.correct_text(" \n").text, " \n")
        for data in [{"text": "abc", "fields": []}, {"text": 1}, {"phrases": []},
                     {"text": "abc", "titles": ["abc"]}]:
            with self.assertRaises(ValueError):
                self.ocr._request(data)

    def test_known_phrase_keeps_letters_that_a_weak_rule_would_drop(self):
        self.ocr.add_term("habitat", context=["canopy", "trees"])
        self.ocr.add_term("woods", context=["canopy", "trees"])
        self.ocr.learn("ofhabitat", "habitat", cues=["density"], source="image")
        self.assertEqual(self.ocr.correct("ofhabitat", context="woods").basis, "shared-cues")
        for level in ("low", "medium"):
            r = self.ocr.correct_text("woods ofhabitat", phrases=["of habitat"], min_confidence=level)
            self.assertEqual((r.text, r.edits[0]["basis"]), ("woods of habitat", "split"))

    def test_negative_confirmation_keeps_an_intact_word(self):
        self.ocr.learn("nowhere", "nowhere", cues=["location"], source="user")
        r = self.ocr.correct_text("location nowhere", phrases=["now here"])
        self.assertEqual(r.text, "location nowhere")
