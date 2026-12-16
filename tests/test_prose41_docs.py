from pathlib import Path
import copy
import json
import runpy
import unittest
from xml.etree import ElementTree

B = Path(__file__).resolve().parents[1]/"benchmarks"
LIB = runpy.run_path(str(B/"prose41.py"))


class ProseBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((B/"prose41.json").read_bytes())

    def test_paired_totals(self):
        d = LIB["validate"](self.data)
        for group in ("windows","live"):
            self.assertEqual(d[group]["straight"]["now"]["all"]["quote"], 0)
            self.assertEqual(d[group]["all"]["old"]["all"]["worse"], 0)
        for mobile in (True,False):
            for zh in (True,False):
                svg=LIB["chart"](d,zh,mobile)
                ElementTree.fromstring(svg)
                self.assertIn("44 → 22",svg)
                self.assertIn("72 → 43",svg)
                self.assertIn("99.390%",svg)

    def test_drift(self):
        for k in ("images","review","miss","errors","n","timed"):
            data=copy.deepcopy(self.data)
            data["windows"]["all"]["now"]["50"][k]+=1
            self.assertRaises(ValueError,LIB["validate"],data)
