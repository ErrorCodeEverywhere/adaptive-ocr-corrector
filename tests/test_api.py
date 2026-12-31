"""Public API, isolation, rollback and parity with the standalone skill."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import Corrector, Result, __version__, match_fields, run


class API(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "history.sqlite3"

    def test_defaults_are_private(self):
        with Corrector("shop") as model:
            model.add_term("MISO", context=["soybean"], variants=["MISQ"])
            answer = model.correct("MISQ", context="soybean")
            self.assertIsInstance(answer, Result)
            self.assertEqual((answer.raw, answer.text, answer.status), ("MISQ", "MISO", "suggestion"))
            self.assertFalse(model.inspect()["pending"])
        with Corrector("shop") as fresh:
            self.assertEqual(fresh.correct("MISQ", context="soybean").status, "review")

    def test_feedback_revision_and_retraction(self):
        with Corrector("shop", self.db) as model:
            key = model.learn("MISQ", "MISO", cues=["soybean"], source="user")
            self.assertEqual(model.correct("MISQ", context="soybean").text, "MISO")
            model.learn("MISQ", "MISQ", cues=["soybean"], source="user", occurrence_id=key)
            self.assertEqual(model.inspect()["confirmed"], 1)
            self.assertEqual(model.correct("MISQ", context="soybean").text, "MISQ")
            model.retract(key)
            self.assertEqual(model.inspect()["confirmed"], 0)
            self.assertEqual(model.inspect()["pending"][0]["id"], key)

    def test_scope_and_feedback_id(self):
        with Corrector("one", self.db) as model:
            result = model.correct("MISQ", occurrence_id="p1")
            self.assertEqual(result.occurrence_id, "p1")
            model.learn("MISQ", "MISO", cues=["soybean"], source="image", occurrence_id="p1")
        with Corrector("two", self.db) as model:
            self.assertEqual(model.correct("MISQ", context="soybean").text, "MISQ")
            with self.assertRaises(ValueError):
                model.retract("p1")
        with Corrector("one", self.db) as model:
            self.assertEqual(model.correct("MISQ", context="soybean").text, "MISO")

    def test_batch_order_protection_and_rollback(self):
        with Corrector("shop") as model:
            fields = [{"id": "a", "raw": "HOM", "context": "火腿"},
                      {"id": "b", "raw": "HOM", "context": "火腿", "protected": True}]
            with self.assertRaises(ValueError):
                model.correct_many(fields + [fields[0]], record=True)
            self.assertEqual(model.inspect()["pending"], [])
            rows = model.correct_many(fields, record=True)
            self.assertEqual([r.text for r in rows], ["HAM", "HOM"])
            self.assertEqual([r.occurrence_id for r in rows], ["a", None])
            self.assertEqual(len(model.inspect()["pending"]), 1)

    def test_reject_unsafe_or_invalid_label(self):
        with Corrector("shop") as model:
            for raw, actual in [("abc", "ABC12"), ("ABC12", "abc")]:
                with self.assertRaises(ValueError):
                    model.learn(raw, actual, cues=["menu"], source="user")
            with self.assertRaises(ValueError):
                model.learn("MISQ", "MISO", cues=["soybean"], source="guess")
            with self.assertRaises(ValueError):
                model.add_term("MISO", context="soybean")
            with self.assertRaises(ValueError):
                model.correct_many([{"raw": "text"}], record=True)
            self.assertEqual(model.inspect()["confirmed"], 0)

    def test_atomic_retraction(self):
        with Corrector("labels", self.db) as model:
            key = model.learn("MISQ", "MISO", cues=["soybean"], source="image")
            with self.assertRaises(ValueError):
                run({"retract": [key, "missing"]}, self.db, "labels", save=True)
            self.assertEqual(model.inspect()["confirmed"], 1)

    def test_cli_and_library_share_title_feedback(self):
        titles = ["Cedar Studio 丝巾", "Alder Studio 丝巾"]
        with Corrector("shop", self.db) as model:
            key = model.learn("Cedar Studio 丝中", titles[0], cues=["服饰标签"], source="user")
        cmd = [sys.executable, "-I", "-B", str(SCRIPTS / "context.py"), "-",
               "--project", "shop", "--db", str(self.db)]
        data = {"titles": titles, "fields": [{"id": "q", "raw": "Alder Studio 丝中"}]}
        out = subprocess.check_output(cmd, input=json.dumps(data).encode())
        self.assertEqual(json.loads(out)["fields"][0]["value"], titles[1])
        subprocess.check_output(cmd + ["--save"], input=json.dumps({"retract": [key]}).encode())
        with Corrector("shop", self.db) as model:
            self.assertEqual(model.correct("Alder Studio 丝中", titles=titles).status, "review")

    def test_catalog_api(self):
        data = {"catalog": ["PI", "Pl"], "fields": [{"id": "x", "raw": "P1"}]}
        self.assertEqual(match_fields(data)[0]["status"], "ambiguous")

    def test_version_and_packaging(self):
        self.assertIn(f'version = "{__version__}"', (ROOT / "pyproject.toml").read_text("utf8"))
        self.assertIn(f'version: "{__version__}"', (SCRIPTS.parent / "SKILL.md").read_text("utf8"))
        self.assertEqual((ROOT / "LICENSE").read_bytes(), (SCRIPTS.parent / "LICENSE").read_bytes())

    def test_license_metadata(self):
        license_id = "LicenseRef-MITNC-1.0"
        terms = (ROOT / "LICENSE").read_text("utf8")
        self.assertIn(f"SPDX-License-Identifier: {license_id}", terms.splitlines())
        self.assertIn("Copyright (c) 2026 ErrorCodeEverywhere", terms.splitlines())
        project = (ROOT / "pyproject.toml").read_text("utf8").splitlines()
        self.assertIn(f'license = "{license_id}"', project)
        self.assertIn('license-files = ["LICENSE"]', project)
        skill = (SCRIPTS.parent / "SKILL.md").read_text("utf8").split("---", 2)[1]
        self.assertIn(f"license: {license_id}", skill.splitlines())
        for name in ("README.md", "README.zh-CN.md"):
            text = (ROOT / name).read_text("utf8")
            self.assertIn("License: MITNC-1.0", text)
            self.assertNotIn("license-MIT-green.svg", text)
