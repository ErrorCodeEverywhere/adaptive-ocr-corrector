"""Check decisions, project boundaries, persistence and correction of mistakes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from context import run


def fixture(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))


def field(raw, context, key="test", **options):
    return {"id": key, "raw": raw, "context": context, **options}


def label(key, raw, word, cue, source="user"):
    return {"id": key, "raw": raw, "actual": word, "cues": [cue], "source": source}


class Context(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "private store" / "test.sqlite3"

    def save(self, data, project="orchard"):
        return run(data, self.db, project, True)

    def check(self, raw, text, project="orchard", **options):
        return run({"fields": [field(raw, text, **options)]}, self.db, project)["fields"][0]

    def inspect(self):
        return run({}, self.db, "orchard", inspect=True)

    def test_food(self):
        row = self.check("HOM", "三明治加火腿")
        self.assertEqual((row["status"], row["value"], row["raw"]), ("suggestion", "HAM", "HOM"))

    def test_real_word_can_be_misread(self):
        self.assertEqual(self.check("FUN", "歌迷见面会")["value"], "FAN")
        self.assertEqual(self.check("FUN", "一位粉丝")["value"], "FAN")
        self.assertEqual(self.check("FUN", "玩得开心")["status"], "keep")
        self.assertEqual(self.check("fun", "it's having fun")["value"], "fun")

    def test_competing_or_missing_senses(self):
        self.assertEqual(self.check("FUN", "粉丝有自己的乐趣")["status"], "review")
        for cue in ["晚饭", "小游戏", ""]:
            self.assertEqual(self.check("FUN", cue)["value"], "FUN")
        self.assertEqual(self.check("HOM", "")["status"], "review")
        self.assertFalse(self.db.exists())

    def test_supporter_and_noodle_senses(self):
        self.assertEqual(self.check("FUN", "我是这位歌手的饭")["value"], "FAN")
        self.assertEqual(self.check("FUN", "点一碗粉丝汤")["value"], "FUN")
        self.assertEqual(self.check("FUN", "今天的晚饭")["value"], "FUN")

    def test_unseen_word_needs_its_own_context(self):
        self.save(fixture("context"))
        self.save(fixture("feedback"))
        self.save({"terms": {"SILK": {"cues": ["丝绸"], "exclude": ["非丝绸"]}}})
        self.assertEqual(self.check("S!LK", "丝绸")["value"], "SILK")
        for text in ["松树", "非丝绸", ""]:
            self.assertEqual(self.check("S!LK", text)["value"], "S!LK")
        self.assertEqual(self.check("SILK", "丝绸")["value"], "SILK")

    def test_protected_readings_not_saved(self):
        rows = self.save({"fields": [field("HOM", "火腿", protected=True),
                                     field("AX01", "火腿", "two")]})["fields"]
        self.assertTrue(all(f["status"] == "protected" for f in rows))
        self.assertEqual(self.inspect()["pending"], [])

    def test_examples(self):
        rows = self.save(fixture("context"))["fields"]
        self.assertEqual([r["value"] for r in rows],
                         ["HAM", "FAN", "FUN", "FUN", "HOM", "ENCORE", "M!NT", "P!NE", "L!ME"])
        later = self.save(fixture("feedback"))
        self.assertEqual([r["value"] for r in later["fields"]], ["LIME", "L!ME"])
        info = self.inspect()
        self.assertEqual(info["learned_pairs"], [{"observed": "!", "intended": "I", "distinct_words": 2}])
        self.assertIn("L!ME", info["terms"]["LIME"]["variants"])

    def test_project_inference_and_collision(self):
        self.save(fixture("context"))
        request = {"project_context": "Game: Orchard Stage", "fields": [field("ENGORE", "返场")]}
        report = run(request, self.db)
        self.assertEqual((report["scope"], report["fields"][0]["value"]), ("inferred", "ENCORE"))
        self.save({"anchors": ["Orchard Stage"]}, "other")
        report = run(request, self.db)
        self.assertEqual((report["scope"], report["fields"][0]["value"]), ("ambiguous", "ENGORE"))
        self.assertEqual(self.check("ENGORE", "返场", "other")["value"], "ENGORE")

    def test_bilingual_key_alignment_only(self):
        self.save({"locales": {"target": {"x": "MINT", "a": "TREE"},
                               "translation": {"x": "薄荷", "b": "松树"}}})
        entries = self.inspect()["terms"]
        self.assertEqual(entries["MINT"]["cues"], ["薄荷"])
        self.assertNotIn("TREE", entries)

    def test_no_self_training(self):
        for _ in range(4):
            self.save(fixture("context"))
        report = self.inspect()
        self.assertEqual((len(report["pending"]), report["confirmed"]), (8, 0))
        self.assertEqual(self.check("L!ME", "青柠")["value"], "L!ME")

    def test_feedback_replay_and_retraction(self):
        self.save(fixture("context"))
        self.save(fixture("feedback"))
        self.save(fixture("feedback"))
        self.assertEqual(self.inspect()["confirmed"], 2)
        self.assertEqual(self.check("L!ME", "青柠", "other")["value"], "L!ME")
        self.save({"feedback": [label("plant-02", "P!NE", "P!NE", "松树")]})
        self.assertEqual(self.inspect()["learned_pairs"], [])
        self.assertEqual(self.check("L!ME", "青柠")["value"], "L!ME")

    def test_same_word_does_not_generalize(self):
        self.save(fixture("context"))
        self.save({"fields": [field("M!NT", "薄荷", "again")]})
        self.save({"feedback": [label(k, "M!NT", "MINT", "薄荷") for k in ["again", "plant-01"]]})
        self.assertEqual(self.check("M!NT", "薄荷")["value"], "MINT")
        self.assertEqual(self.check("M!NT", "薄荷")["candidates"][0]["confirmations"], 2)
        self.assertEqual(self.check("M!NT", "其他")["value"], "M!NT")
        self.assertEqual(self.inspect()["learned_pairs"], [])

    def test_negative_feedback_blocks_suggestion(self):
        self.save({"fields": [field("FUN", "粉丝")]})
        self.save({"feedback": [label("test", "FUN", "FUN", "粉丝")]})
        self.assertEqual(self.check("FUN", "粉丝")["status"], "review")
        self.assertEqual(self.check("FUN", "歌迷")["value"], "FAN")

    def test_ascii_boundary_and_context_privacy(self):
        self.save({"terms": {"SIGN": {"cues": ["fan"], "variants": ["SICN"]}},
                   "fields": [field("SICN", "private sentence fantasy")]})
        self.assertEqual(self.check("SICN", "fantasy")["value"], "SICN")
        self.assertEqual(self.check("SICN", "a fan.")["value"], "SIGN")
        self.assertNotIn(b"private sentence", self.db.read_bytes())

    def test_reject_wrong_project_id_or_source_and_rollback(self):
        self.save(fixture("context"))
        good = label("plant-01", "M!NT", "MINT", "薄荷")
        for bad in [dict(good, source="guess"), dict(good, id="missing"), dict(good, raw="other")]:
            with self.assertRaises(ValueError):
                self.save({"feedback": [good, bad]})
        with self.assertRaises(ValueError):
            self.save({"feedback": [good]}, "other")
        with self.assertRaises(ValueError):
            self.save({"fields": [field("different", "", "plant-01")]})
        self.assertEqual(self.inspect()["confirmed"], 0)

    def test_requires_explicit_scope_to_write(self):
        with self.assertRaises(ValueError):
            run(fixture("context"), self.db, save=True)
        self.assertFalse(self.db.exists())
        with self.assertRaises(ValueError):
            run(fixture("feedback"), self.db, "orchard")

    def test_cli_preference(self):
        cmd = [sys.executable, "-I", "-B", str(SCRIPTS / "context.py"), "-", "--auto",
               "--project", "orchard", "--db", str(self.db)]
        def invoke():
            result = subprocess.run(cmd, input=json.dumps(fixture("context")).encode(),
                                    capture_output=True, check=True)
            return json.loads(result.stdout)
        self.assertFalse(invoke()["saved"])
        self.assertFalse(self.db.exists())
        self.db.parent.mkdir()
        pref = self.db.parent / "preferences.json"
        pref.write_text('{"learning":true}', encoding="utf-8")
        self.assertTrue(invoke()["saved"])
        self.assertEqual(len(self.inspect()["pending"]), 8)
        pref.write_text('{"learning":false}', encoding="utf-8")
        self.assertFalse(invoke()["saved"])
