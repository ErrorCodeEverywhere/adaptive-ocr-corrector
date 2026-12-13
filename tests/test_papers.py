"""Check the saved OCR examples without a local image recognizer."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "ocr-context-corrector" / "scripts"))
from adaptive_ocr import run


class PaperExamples(unittest.TestCase):
    def test_reviewed_tokens_and_uncertain_control(self):
        path = ROOT / "examples" / "papers" / "paper-terms.json"
        example = json.loads(path.read_text("utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "isolated.sqlite3"
            rows = run(example, db, "papers")["fields"]
            self.assertFalse(db.exists())
        self.assertEqual([r["value"] for r in rows],
                         ["forest", "valuable", "increased", "cell", "cen"])
        self.assertEqual(rows[-1]["status"], "review")
        self.assertEqual([r["raw"] for r in rows], [r["raw"] for r in example["fields"]])
