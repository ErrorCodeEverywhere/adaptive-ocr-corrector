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
            self.assertEqual(text.splitlines()[0], "# Adaptive OCR Corrector")
            self.assertIn(version, text[:500])
            self.assertIn("python -m pip install .", text)
            self.assertIn("adaptive-ocr --self-test", text)
            self.assertIn("results/b22-paired.csv", text)
            self.assertIn("figures/engines-all-mobile.svg", text[:1200])
            self.assertIn("figures/engines-all.svg", text[:1200])
            self.assertIn("RELEASE.md", text)
            self.assertNotIn("installer/LITE.md", text)
            from test_source_distribution import check_download_targets
            check_download_targets(self, name, text)
            self.assertNotIn("-win-x64.zip",text)
            self.assertNotIn("0.37.0a1",text[:2800])
