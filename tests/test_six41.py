"""Check coverage, score labels and paired count consistency offline."""
from pathlib import Path
import copy
import json
import runpy
import unittest
from xml.etree import ElementTree

B = Path(__file__).resolve().parents[1]/"benchmarks"
MOD = runpy.run_path(str(B/"six41.py"))


class SixEngineResults(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((B/"six41.json").read_bytes())

    def test_coverage(self):
        d=MOD["validate"](self.data)
        for zh in (False,True):
            for mobile in (False,True):
                root=ElementTree.fromstring(MOD["chart"](d,zh,mobile))
                self.assertEqual(len(root.findall("{*}rect")), 1+2*6*3*4)
                labels=[node.text for node in root.findall("{*}text")]
                self.assertFalse({"All", "合计", "综合"}.intersection(labels))
                self.assertNotIn(" pp", " ".join(labels))
                for key,title in MOD["NAMES"].items():
                    self.assertIn(title,labels)
                    for mode in MOD["MODES"]:
                        rows=d["results"][key]["all"][mode]
                        self.assertEqual(rows['all']['images'],144)
                        for size in ("100", "75", "50"):
                            r = rows[size]
                            val=1-r["errors"]/r["n"]
                            self.assertIn(f"{val:.2%}" if val>=0 else "0%*",labels)

    def test_reject_inconsistent_totals(self):
        for name in ("errors","n","better","images","review","calls","failed"):
            altered=copy.deepcopy(self.data)
            altered["results"]["paddle"]["all"]["now"]["75"][name]+=1
            self.assertRaises(ValueError,MOD["validate"],altered)
        self.data["results"].pop("vl")
        self.assertRaises(ValueError,MOD["validate"],self.data)
