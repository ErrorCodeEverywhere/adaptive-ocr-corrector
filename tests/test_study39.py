"""Exercise paired accounting on small, independently scored strings."""
from pathlib import Path
import itertools
import runpy
import unittest

STUDY = Path(__file__).resolve().parents[1] / 'benchmarks/study39'
SCORER = runpy.run_path(str(STUDY / 'score39.py'))
DIAG = runpy.run_path(str(STUDY / 'diagnose39.py'))


def distance(a, b):
    last = list(range(len(b)+1))
    for i, c in enumerate(a, start=1):
        row = [i]
        for j, d in enumerate(b, start=1):
            row.append(min(last[j]+1, row[-1]+1, last[j-1]+(c != d)))
        last = row
    return last[-1]


class PairedStudyTests(unittest.TestCase):
    def test_alignment(self):
        samples = [''.join(x) for n in range(4) for x in itertools.product("ab−", repeat=n)]
        for before in samples:
            for after in samples:
                edits = distance(before, after)
                self.assertEqual(SCORER['dist'](before, after), edits)
                wrong, extra = SCORER['positions'](before, after, edits)
                self.assertEqual(len(wrong)+sum(extra.values()), edits)
                self.assertTrue(all(0 <= i < len(before) for i in wrong))

    def test_exact_content(self):
        self.assertEqual(SCORER['norm']("e\u0301  −\n3.5 µA"), "é−3.5µA")
        self.assertNotEqual(SCORER['norm']("−3 V"), SCORER['norm']("-3 v"))
        self.assertEqual(SCORER['alpha']("−3 V"), SCORER['alpha']("-3 v"))

    def test_table_diagnostic_preserves_original_score(self):
        x = {"ref": "1.5 ± 0.2", "group": "grid"}
        t = '<table><tr><td colspan="2">1.5 ± 0.2</td></tr></table>'
        result = {"text": t, "raw": t, "review": False, "warnings": [], "calls": []}
        counts = DIAG["diagnostic"](x, result)
        self.assertGreater(counts['strict'], 0)
        self.assertEqual(counts['visible'], 0)
        self.assertEqual(counts['digits_exact'], 1)
        self.assertEqual(result["text"], t)
        self.assertEqual(DIAG["diagnostic"](dict(x, group="paper"), result)['html'], 0)
        for bad in ("<table>1.5", "<table><a>1.5</a></table>"):
            self.assertEqual(DIAG['plain'](bad), (bad, 0))
