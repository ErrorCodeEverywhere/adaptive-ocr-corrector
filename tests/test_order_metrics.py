import copy
import json
from pathlib import Path
import runpy
import unittest
from xml.etree import ElementTree as ET

BENCH = Path(__file__).resolve().parents[1] / "benchmarks"
LIB = runpy.run_path(str(BENCH / "order38.py"))


class OrderBenchmarkTests(unittest.TestCase):
    def test_scores_and_labels(self):
        data = LIB["validate"](json.loads((BENCH / "order38.json").read_bytes()))
        for zh in (False, True):
            for mobile in (False, True):
                svg = LIB["chart"](data, zh, mobile)
                self.assertEqual(len(ET.fromstring(svg).findall("{*}rect")), 41)
                self.assertIn("15/36 → 36/36", svg)
                for mode in LIB["MODES"]:
                    row = data["fresh"][mode]["all"]
                    self.assertIn(f'{1-row["strict"]/row["strict_n"]:.2%}', svg)

    def test_mismatched_totals_or_denominators_fail(self):
        data = json.loads((BENCH / "order38.json").read_bytes())
        for field in ("strict", "strict_n", "calls", "ok", "images"):
            candidate = copy.deepcopy(data)
            candidate["fresh"]["current"]["50"][field] += 1
            self.assertRaises(ValueError, LIB["validate"], candidate)
