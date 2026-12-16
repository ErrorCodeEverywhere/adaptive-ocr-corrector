import copy
import json
from pathlib import Path
import runpy
import unittest
from xml.etree import ElementTree as ET

BENCH=Path(__file__).resolve().parents[1]/"benchmarks"
LIB=runpy.run_path(str(BENCH/"clean40.py"))


class TableBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((BENCH/"clean40.json").read_bytes())

    def test_sets_and_modes(self):
        d=LIB['validate'](self.data)
        self.assertEqual(d['live']['all']['current']['all']['converted'],12)
        self.assertEqual(d['regression']['grid']['current']['all']['converted'],90)
        for zh in (False,True):
            for mobile in (False,True):
                chart=LIB['chart'](d,zh,mobile)
                ET.fromstring(chart)
                for value in ("92.64%","99.78%","99.72%","67.19%"):
                    self.assertIn(value,chart)

    def test_reject_invalid_review_and_time_totals(self):
        for key in ("n","errors","caught","unnecessary","missed","images"):
            d=copy.deepcopy(self.data)
            d['live']['all']['current']['100'][key]+=1
            self.assertRaises(ValueError,LIB['validate'],d)
        self.data['regression']['all']['current']['all']['seconds']=1
        self.assertRaises(ValueError,LIB['validate'],self.data)
