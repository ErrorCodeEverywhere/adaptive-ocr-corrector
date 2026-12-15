"""Protect paired scores from denominator, count and version drift."""
import copy
import json
from pathlib import Path
import runpy
import unittest
from xml.etree import ElementTree as ET

B = Path(__file__).resolve().parents[1] / "benchmarks"
TOOLS = runpy.run_path(str(B / "validation39.py"))


class FrozenTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((B / "validation39.json").read_bytes())

    def test_source_denominators(self):
        d = TOOLS['validate'](self.data)
        self.assertEqual(TOOLS['rows'](d, 'prose')[0]['images'], 900)
        for source, n in zip(TOOLS["GROUPS"], (31075, 25805, 29764, 27559, 20396)):
            self.assertEqual([r["strict_n"] for r in TOOLS["rows"](d, source, "50")], [n]*5)
        for zh in (False, True):
            for mobile in (False, True):
                s = TOOLS['chart'](d, zh, mobile)
                self.assertEqual(len(ET.fromstring(s).findall("{*}rect")), 41)
                for r in TOOLS['rows'](d):
                    self.assertIn(f'{1-r["strict"]/r["strict_n"]:.2%}', s)
                    self.assertIn(f'{r["seconds"]:.2f} s', s)

    def test_corrupt_counts(self):
        for name in ("strict_n", "strict", "images", "timed", "new_wrong", "new_insert", "review"):
            data = copy.deepcopy(self.data)
            data['groups']['prose']['prior']['75'][name] += 1
            self.assertRaises(ValueError, TOOLS["validate"], data)
        self.data["tested"] = self.data["version"]
        self.assertRaises(ValueError, TOOLS["validate"], self.data)
