"""Regression cases independent of the historical game screenshots."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from context import run, learn_pairs
from titles import TitleIndex


def fixture(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))


def predict(raw, titles, history=(), text="label"):
    index = TitleIndex(titles, history)
    row = {"raw": raw, "status": "review"}
    index.review(row, text)
    return row


class TestTitles(unittest.TestCase):
    def setUp(self):
        self.titles = fixture("titles")["titles"]
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "history.sqlite3"

    def test_cross_title_feedback_and_revision(self):
        data = fixture("titles-feedback")
        probe = {"fields": data["fields"], "titles": self.titles}
        run(fixture("titles"), self.path, "shop", True)
        self.assertEqual(run(probe, self.path, "shop")["fields"][0]["status"], "review")
        after = run(data, self.path, "shop", True)
        self.assertEqual([r["value"] for r in after["fields"]], ["Alder Studio 丝巾", "Alder Studio 丝"])
        self.assertEqual(after["fields"][0]["basis"], "learned-part")
        self.assertEqual(run(probe, self.path, "other")["fields"][0]["status"], "review")
        label = data["feedback"][0]
        label["actual"] = label["raw"]
        run({"feedback": [label]}, self.path, "shop", True)
        self.assertEqual(run(probe, self.path, "shop")["fields"][0]["status"], "review")

    def test_cross_word_from_two_terms(self):
        titles = ["Olive Club 外衣", "Birch Club 大衣", "Beech Club 上衣"]
        history = [("Olive Club 外农", titles[0], ["label"]),
                   ("Birch Club 大农", titles[1], ["label"])]
        raw = "Beech Club 上农"
        self.assertEqual(predict(raw, titles, history[:1]*3)["status"], "review")
        self.assertEqual(predict(raw, titles, history)["value"], titles[2])

    def test_distinct_words_with_extra_edits(self):
        rows = [("P!NEAPLE", "PINEAPPLE", []), ("C!NNAON", "CINNAMON", [])]
        self.assertEqual(learn_pairs(rows), {("!", "I"): 2})
        self.assertEqual(learn_pairs(rows + [("C!T", "CAT", [])]), {})
        self.assertEqual(learn_pairs(rows[:1]*4), {})

    def test_cross_word_in_plain_mode(self):
        observed = ["P!NEAPLE", "C!NNAON"]
        terms = ["PINEAPPLE", "CINNAMON"]
        run({"fields": [{"id": str(i), "raw": x} for i, x in enumerate(observed)]},
            self.path, "shop", True)
        feedback = [{"id": str(i), "raw": raw, "actual": word, "source": "image",
                     "cues": ["ingredients"]} for i, (raw, word) in enumerate(zip(observed, terms))]
        report = run({"feedback": feedback, "terms": {"LIME": {"cues": ["青柠"]}},
                      "fields": [{"id": "new", "raw": "L!ME", "context": "青柠"},
                                 {"id": "other", "raw": "L!ME", "context": "无关"}]},
                     self.path, "shop", True)
        self.assertEqual([row["value"] for row in report["fields"]], ["LIME", "L!ME"])

    def test_exact_and_collision(self):
        self.assertEqual(predict("ALDER studio 丝 巾", self.titles)["status"], "keep")
        row = predict("ALDER studio 丝 巾", self.titles + ["ALDER Studio 丝巾"])
        self.assertEqual((row["basis"], row["status"]), ("collision", "review"))

    def test_conflicting_aliases(self):
        history = [("Cedar Studio 丝中", "Cedar Studio 丝巾", ["label"]),
                   ("Maple Studio 丝中", "Maple Studio 丝带", ["label"])]
        row = predict("Alder Studio 丝中", self.titles + ["Maple Studio 丝带"], history)
        self.assertEqual(row["basis"], "part-conflict")

    def test_reject_ambiguous_or_clipped(self):
        titles = ["Stone Select Glass", "Stone Select Grass", "Stone Select Grow"]
        for raw in ["Stone Select Gr", "Stone Select G", "Stone Select Gxass",
                    "Stone Select", "Select Grass", "Stone Select Select Glass", "unrelated"]:
            with self.subTest(raw=raw):
                self.assertEqual(predict(raw, titles)["status"], "review")

    def test_valid_parts_cannot_be_swapped(self):
        titles = ["River Choice Basket", "Rider Choice Jacket"]
        self.assertEqual(predict("River Choice Jacket", titles)["status"], "review")

    def test_mixed_scripts_and_marker(self):
        titles = ["River Studio 短袖上衣", "River Studio 裤子"]
        for raw in ["River Studlo 短袖上衣", "短袖River上衣", "RiverStudio短袖上"]:
            self.assertEqual(predict(raw, titles)["value"], titles[0])
        self.assertEqual(predict("未知River物品", titles)["status"], "review")

    def test_no_dominant_marker(self):
        titles = ["Almond Biscuit", "Cocoa Brownie"]
        self.assertEqual(predict("Almnd Biscuit", titles)["value"], titles[0])

    def test_feedback_veto_and_boundary(self):
        raw = "Cedr Studio 帽子"
        history = [(raw, raw, ["fan"])]
        self.assertEqual(predict(raw, self.titles, history, "fan")["status"], "review")
        self.assertEqual(predict(raw, self.titles, history, "fantasy")["value"], self.titles[1])

    def test_protected_and_invalid(self):
        for raw in ["Cedar Studio 001", "Cedar Studio 丝巾"]:
            row = run({"titles": self.titles,
                       "fields": [{"id": "x", "raw": raw, "protected": raw.endswith("巾")}]},
                      self.path, "shop", True)["fields"][0]
            self.assertEqual(row["status"], "protected")
        self.assertFalse(run({}, self.path, "shop", inspect=True)["pending"])
        for titles in [[], 5, [""]]:
            with self.assertRaises(ValueError):
                run({"titles": titles}, self.path)

    def test_cli_demo(self):
        def invoke(name):
            cmd = [sys.executable, "-I", "-B", str(SCRIPTS / "context.py"),
                   str(ROOT / "examples" / (name + ".json")), "--project", "shop",
                   "--db", str(self.path), "--save"]
            return json.loads(subprocess.check_output(cmd))["fields"]
        self.assertEqual(invoke("titles")[0]["status"], "review")
        self.assertEqual(invoke("titles-feedback")[0]["value"], "Alder Studio 丝巾")
