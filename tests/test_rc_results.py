"""Keep historical measurements distinct from the candidate acceptance check."""
from pathlib import Path
import csv
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CandidateResults(unittest.TestCase):
    def test_matched_counts(self):
        with (ROOT/"benchmarks/rc1.csv").open(encoding="utf-8-sig") as f:
            rows={(r["size"],r["mode"]):r for r in csv.DictReader(f)}
        self.assertEqual(len(rows),24)
        for mode in ("direct","pad","old","rc","medium","low"):
            pooled=rows["all",mode]
            self.assertEqual((pooled["images"],pooled["n"]),("144","41706"))
            for key in ("images","n","errors","exact","ae","an","new_wrong","fixed","insertions"):
                self.assertEqual(int(pooled[key]),sum(int(rows[s,mode][key]) for s in ("100","75","50")))
        for s in ("100","75","50","all"):
            self.assertEqual(rows[s,"old"]["errors"],rows[s,"rc"]["errors"])
            self.assertEqual(rows[s,"rc"]["changes"],"0")
        self.assertEqual(rows["100","rc"]["ae"],"24")
        self.assertEqual(rows["all","rc"]["miss"],"5")

    def test_candidate_docs(self):
        import re
        version = re.search(r'^version = "([^"]+)"', (ROOT/"pyproject.toml").read_text("utf8"), re.M)[1]
        for name in ("README.md","README.zh-CN.md"):
            text=(ROOT/name).read_text("utf8")
            self.assertEqual(text.splitlines()[1], "# Adaptive OCR Corrector v"+version)
            self.assertEqual(text.count("# Adaptive OCR Corrector v"),1)
            self.assertIn(f"Adaptive-OCR-{version}-win-x64.zip", text)
            self.assertNotIn("installer/LITE.md", text)
            self.assertIn("1.0.0rc4",text[:1700])
            self.assertIn("benchmarks/rc1.md",text[:1700])
            self.assertIn("benchmarks/six100-",text[:500])
            self.assertNotIn("0.37.0a1",text[:2800])
