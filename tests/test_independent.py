"""Ensure the independent set stays paired and scores are derived from raw distances."""
import json
from pathlib import Path
import runpy
import unittest
import xml.etree.ElementTree as ET

B = Path(__file__).resolve().parents[1]/"benchmarks"
M = runpy.run_path(str(B/"independent.py"))


class IndependentStudyTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((B/"independent.json").read_bytes())

    def test_versions_and_pairs(self):
        self.assertEqual(self.data["baseline"], "0.23.0a1")
        stats=M["aggregate"](self.data)
        self.assertEqual(stats["all"]["accurate"]["n"],304113)
        for key in M["FIELDS"]:
            self.assertEqual(stats["all"][key]["edits"],sum(stats[s][key]["edits"] for s in M["SCALES"]))
        self.data["scales"]["50"].popitem()
        with self.assertRaises(ValueError):
            M["aggregate"](self.data)

    def test_negative_distance_rejected(self):
        next(iter(self.data["scales"]["75"].values()))["edits"][0]=-1
        with self.assertRaises(ValueError):
            M["aggregate"](self.data)

    def test_sample_hash_collision_rejected(self):
        r=self.data["scales"]
        r["75"]["rust-000"]["sha"]=r["100"]["rust-000"]["sha"]
        with self.assertRaises(ValueError):
            M["aggregate"](self.data)

    def test_bars(self):
        stats=M["aggregate"](self.data)
        for zh in (True,False):
            for mobile in (True,False):
                root=ET.fromstring(M["svg"](self.data,stats,zh,mobile))
                bars={x.get("id"):float(x.get("width")) for x in root.iter() if x.tag.endswith("rect") and x.get("id")}
                self.assertEqual(len(bars),72)
                for scale in M["SCALES"]:
                    for engine in M["ENGINES"]:
                        for stage in M["STAGES"]:
                            expected=stats[scale][engine+"_"+stage]["value"]
                            span=(584-16-164-30)/4 if mobile else (1040-30-242-60)/4
                            self.assertAlmostEqual(bars[f"s{scale}-{engine}-{stage}"]/span,expected,places=6)
                self.assertFalse(any(x.tag.endswith("script") for x in root.iter()))

    def test_floor_is_labeled_and_not_excluded(self):
        for row in self.data["scales"]["50"].values():
            row['edits'][M['FIELDS'].index("glm_native")]=2*row["n"]
        s=M["aggregate"](self.data)["50"]["glm_native"]
        self.assertEqual(s["edits"],202742)
        self.assertEqual(M["percent"](s),"0.000%*")
