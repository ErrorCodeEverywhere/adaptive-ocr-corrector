"""Per-connection reuse must never reuse a decision or swallow an update."""

from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import Corrector, context, run


class IndexReuse(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "review.sqlite3"

    def open(self):
        model = Corrector("labels", self.db)
        self.addCleanup(model.close)
        return model

    def test_no_rebuild_for_new_context_or_pending_observations(self):
        with patch.object(context, "build_index", wraps=context.build_index) as build:
            model = self.open()
            model.add_term("MISO", context=["soybean"], variants=["MISQ"])
            self.assertEqual(build.call_count, 0)
            first = model.correct("MISQ", context="soybean")
            self.assertEqual(first.text, "MISO")
            first.candidates[0]["matched"].clear()
            self.assertEqual(model.correct("MISQ", context="other").status, "review")
            again = model.correct("MISQ", context="soybean", occurrence_id="observation")
            self.assertEqual(again.candidates[0]["matched"], ["soybean"])
            self.assertEqual(model.correct("MISQ", context="soybean", protected=True).status,
                             "protected")
            self.assertEqual(build.call_count, 1)
            model.add_term("MISO", context=["paste"], variants=["MISQ"])
            self.assertEqual(model.correct("MISQ", context="soybean").status, "review")
            self.assertEqual(model.correct("MISQ", context="paste").text, "MISO")
            self.assertEqual(build.call_count, 2)

    def test_external_updates_in_both_journal_modes(self):
        for mode in ("DELETE", "WAL"):
            with self.subTest(mode=mode):
                db = self.db.with_name(mode + ".sqlite3")
                connection = sqlite3.connect(db)
                try:
                    connection.execute(f"PRAGMA journal_mode={mode}").fetchone()
                finally:
                    connection.close()
                with Corrector("labels", db) as reader, Corrector("labels", db) as writer:
                    self.assertEqual(reader.correct("MISQ", context="paste").status, "review")
                    key = writer.learn("MISQ", "MISO", cues=["paste"], source="user")
                    self.assertEqual(reader.correct("MISQ", context="paste").text, "MISO")
                    writer.learn("MISQ", "MISQ", cues=["paste"], source="image", occurrence_id=key)
                    self.assertEqual(reader.correct("MISQ", context="paste").status, "keep")
                    writer.retract(key)
                    self.assertEqual(reader.correct("MISQ", context="paste").status, "review")
                    writer.add_term("MISO", context=["paste"], variants=["MISQ"])
                    self.assertEqual(reader.correct("MISQ", context="paste").text, "MISO")

    def test_standalone_process_invalidates_live_reader(self):
        model = self.open()
        key = model.learn("MISQ", "MISO", cues=["paste"], source="image")
        self.assertEqual(model.correct("MISQ", context="paste").text, "MISO")
        subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "context.py"), "-",
                        "--db", str(self.db), "--project", "labels", "--save"],
                       input=('{"retract":["' + key + '"]}').encode(), check=True, capture_output=True)
        self.assertEqual(model.correct("MISQ", context="paste").status, "review")

    def test_mutated_catalog_and_switching_modes(self):
        model = self.open()
        catalog = ["Cedar Studio 丝巾", "Alder Studio 丝巾"]
        source = "Cedr Studio 丝巾"
        with patch.object(context, "TitleIndex", wraps=context.TitleIndex) as index:
            self.assertEqual(model.correct(source, titles=catalog).text, catalog[0])
            self.assertEqual(model.correct(source, titles=list(catalog)).text, catalog[0])
            self.assertEqual(index.call_count, 1)
            catalog[0] = "Ocean Studio 丝巾"
            self.assertEqual(model.correct(source, titles=catalog).status, "review")
            self.assertEqual(index.call_count, 2)
            self.assertEqual(model.correct("FUN", context="粉丝").text, "FAN")
            self.assertEqual(model.correct("FUN", context="粉丝", titles=catalog).status, "review")
            self.assertEqual(index.call_count, 3)
            with self.assertRaises(ValueError):
                model.correct(source, titles=[])

    def test_first_read_then_record_and_rollback(self):
        model = self.open()
        self.assertEqual(model.correct("HOM", context="火腿").text, "HAM")
        with self.assertRaises(ValueError):
            model.correct_many([{"id": "x", "raw": "HOM"}, {"id": "x", "raw": "FUN"}],
                               record=True)
        self.assertFalse(model.inspect()["pending"])
        self.assertEqual(model.correct("MISQ", occurrence_id="x").occurrence_id, "x")
        with self.assertRaises(ValueError):
            model.learn("bad", "MISO", occurrence_id="x", cues=["paste"], source="user")
        model.learn("MISQ", "MISO", occurrence_id="x", cues=["paste"], source="user")
        self.assertEqual(model.correct("MISQ", context="paste").text, "MISO")
        self.assertEqual(run({}, self.db, "labels", inspect=True)["confirmed"], 1)

    def test_close_drops_state_and_read_after_close_fails(self):
        model = self.open()
        model.correct("HOM")
        model.close()
        self.assertFalse(model._cache)
        with self.assertRaises(sqlite3.ProgrammingError):
            model.correct("HOM")

    def test_one_shot_writes_still_report_counts(self):
        data = {"fields": [{"id": "a", "raw": "MISQ"}]}
        run(data, self.db, "labels", save=True)
        feedback = {"feedback": [{"id": "a", "raw": "MISQ", "actual": "MISO",
                                  "cues": ["paste"], "source": "image"}]}
        changed = run(feedback, self.db, "labels", save=True)
        self.assertEqual(changed, {"project": "labels", "scope": "explicit", "saved": True,
                                   "confirmed": 1, "fields": []})
        self.assertEqual(run({"retract": ["a"]}, self.db, "labels", save=True)["confirmed"], 0)
        self.assertEqual(run({"titles": ["Elm Studio Red", "Oak Studio Blue"]},
                             self.db, "labels", save=True)["title_patterns"]["marker"], "studio")
