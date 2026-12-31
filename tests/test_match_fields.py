"""Regression tests for field matching. No OCR engine or network required."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from match_fields import match


def one(raw, catalog, reads=None, **options):
    field = {"id": "p1", "raw": raw, "reads": reads or []}
    return match({"fields": [field], "catalog": catalog, **options})[0]


class Matching(unittest.TestCase):
    def test_exact_wins(self):
        self.assertEqual(one("O1", ["01", "O1"])["candidates"], ["O1"])

    def test_split_and_fused(self):
        for raw, expected in [("系纟充", "系统"), ("木几器", "机器"), ("现代体", "现代亻本"),
                              ("rnodem", "modem"), ("do", "clo"), ("vvave", "wave")]:
            with self.subTest(raw=raw):
                row = one(raw, [expected])
                self.assertEqual((row["raw"], row["status"], row["candidates"]),
                                 (raw, "suggestion", [expected]))

    def test_ambiguous_even_with_duplicates(self):
        row = one("A1", ["Al", "AI", "Al"], ["A1", "A1"])
        self.assertEqual((row["status"], row["candidates"]), ("ambiguous", ["AI", "Al"]))

    def test_conflicting_exact_reads(self):
        row = one("A10", ["A10", "A1O"], ["A10", "A1O"])
        self.assertEqual(row["status"], "conflict")
        self.assertEqual(row["candidates"], [])
        self.assertEqual(row["evidence"][-1]["candidates"], ["A1O"])

    def test_unmatched_read_blocks_consensus(self):
        self.assertEqual(one("A1", ["A1"], ["?"])["status"], "conflict")

    def test_shared_hit(self):
        row = one("A1", ["Al", "AI"], ["Al"])
        self.assertEqual((row["status"], row["candidates"]), ("suggestion", ["Al"]))

    def test_later_catalog(self):
        self.assertEqual(one("X99", ["X98"])["status"], "unmatched")
        self.assertEqual(one("X99", ["X98", "X99"])["status"], "exact")

    def test_preserve_unicode_and_boundaries(self):
        for raw, expected in [("Α1", "A1"), ("é", "e\u0301"), ("１", "1"),
                              ("002", "2"), ("A B", "AB"), ("a", "A"), ("-1", "1")]:
            self.assertEqual(one(raw, [expected], join_han=True)["status"], "unmatched")

    def test_multi_edit_opt_in(self):
        self.assertEqual(one("ABIOO", ["AB100"], max_edits=2)["status"], "unmatched")
        self.assertEqual(one("ABIOO", ["AB100"], max_edits=3)["status"], "suggestion")
        self.assertEqual(one("O", ["0"], max_edits=0)["status"], "unmatched")
        self.assertEqual(one("Al0", ["A10", "A1O"], max_edits=2)["status"], "ambiguous")

    def test_optional_space_handling(self):
        raw = "机  体 编 号 01"
        catalog = ["机体编号 01"]
        self.assertEqual(one(raw, catalog)["status"], "unmatched")
        row = one(raw, catalog, join_han=True, max_edits=0)
        self.assertEqual((row["raw"], row["status"]), (raw, "suggestion"))
        self.assertEqual(row["evidence"][0]["lookup"], catalog[0])
        self.assertEqual(one(raw, [raw, *catalog], join_han=True)["candidates"], [raw])

    def test_rules_are_local_and_nonrecursive(self):
        pairs = [["未", "末"], ["末", "朱"]]
        row = one("未", ["末", "朱"], pairs=pairs, max_edits=2)
        self.assertEqual(row["candidates"], ["末"])
        self.assertEqual(one("O", ["0"], pairs=pairs)["status"], "unmatched")
        self.assertEqual(one("AB", ["AC"], pairs=[["AB", "AC"]])["status"], "suggestion")

    def test_reject_bad_inputs(self):
        for options in [{"max_edits": True}, {"max_edits": 4}, {"pairs": [["X", ""]]},
                        {"join_han": 1}, {"pair": []}, {"pairs": ["ab"]}]:
            with self.assertRaises(ValueError):
                one("A", ["A"], **options)
        for value in ["", " ", 1, "a" * 257]:
            with self.assertRaises(ValueError):
                one(value, ["A"])

    def test_no_cross_record_matching(self):
        fields = [{"id": "a", "raw": "A"}, {"id": "b", "raw": "01"}]
        self.assertEqual([r["status"] for r in match({"catalog": ["A01"], "fields": fields})],
                         ["unmatched", "unmatched"])
        with self.assertRaises(ValueError):
            match({"catalog": ["A"], "fields": fields * 2})

    def test_cli_example(self):
        path = ROOT / "examples" / "fields.json"
        before = path.read_bytes()
        with tempfile.TemporaryDirectory() as cwd:
            result = subprocess.run([sys.executable, str(SCRIPTS / "match_fields.py"), str(path)],
                                    cwd=cwd, capture_output=True, check=True)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual([r["status"] for r in json.loads(result.stdout)],
                         ["exact", "suggestion", "suggestion", "suggestion",
                          "ambiguous", "conflict", "unmatched"])

    def test_invalid_json_cli(self):
        with tempfile.TemporaryDirectory() as cwd:
            path = Path(cwd) / "bad.json"
            path.write_text("{", encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPTS / "match_fields.py"), str(path)],
                                    cwd=cwd, capture_output=True)
        self.assertEqual((result.returncode, result.stdout), (2, b""))


if __name__ == "__main__":
    unittest.main()
