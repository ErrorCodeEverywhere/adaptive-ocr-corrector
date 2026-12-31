import csv
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]

class LearningEvidenceTests(unittest.TestCase):
    def test_accounting_and_undo(self):
        with (ROOT/"benchmarks/learning-rc3.csv").open(encoding="utf-8") as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),26)
        for r in rows:
            self.assertEqual(r["undo"],r["before"])
            self.assertLessEqual(int(r['better'])+int(r['worse']),int(r['images']))
            if not int(r['labels']):
                self.assertEqual(r['before'],r['after'])
        self.assertEqual(sum(int(r['worse']) for r in rows if r['dataset']=='initial'),25)
        self.assertEqual(sum(int(r['worse']) for r in rows if r['dataset']!='initial'),0)
        self.assertEqual(len({r["engine"] for r in rows if r["dataset"]=="six"}),6)

    def test_guide_assets_and_commands(self):
        for f in ("README.md","README.zh-CN.md","START-HERE.md"):
            text=(ROOT/f).read_text('utf8')
            self.assertIn("installer/LEARNING.md",text)
            from test_source_distribution import check_download_targets
            check_download_targets(self, f, text)
            self.assertIn("python -m pip install .",text)
            self.assertIn("adaptive-ocr --self-test",text)
        for name in ("review-en","review-zh-CN","library-en","library-zh-CN"):
            self.assertTrue((ROOT/"installer/guide"/(name+".png")).is_file())
