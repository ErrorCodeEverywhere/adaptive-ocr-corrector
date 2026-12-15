import copy
from pathlib import Path
import json
import runpy
import unittest

B=Path(__file__).resolve().parents[1]/"benchmarks"
LIB=runpy.run_path(str(B/"select37.py"))

class PageMetricsTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((B/"select37.json").read_bytes())

    def test_three_separate_cohorts(self):
        data=LIB['validate'](self.data)
        self.assertEqual(data['hold']['adaptive']['all']['images'],48)
        self.assertEqual(data['old']['adaptive']['all']['mixed'],21)
        self.assertEqual(data['old']['adaptive']['all']['smart'],0)
        for lang in (True,False):
            for mobile in (True,False):
                chart=LIB['chart'](data,lang,mobile)
                self.assertIn('100.000%',chart)
                self.assertIn('99.913%',chart)
                self.assertIn('97.870%',chart)

    def test_inconsistent_scores_rejected(self):
        for field in ('images','smart','whole','split','n'):
            data=copy.deepcopy(self.data)
            data['hold']['adaptive']['75'][field]+=1
            self.assertRaises(ValueError,LIB['validate'],data)
