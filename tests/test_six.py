"""Validate matched denominators, chart provenance, and the zero-read control."""
import copy
import json
from pathlib import Path
import runpy
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "benchmarks"
LIB = runpy.run_path(str(B/"six34.py"))


class CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prose = json.loads((B/"independent.json").read_bytes())
        cls.data = json.loads((B/"six34.json").read_bytes())
        cls.scores = LIB["aggregate"](cls.prose,cls.data)

    def test_all_tasks_and_sizes_include_the_same_readers(self):
        for size in LIB["SIZES"]:
            for block in self.scores[size]:
                self.assertEqual(set(block),set(LIB["ENGINES"]))
                self.assertEqual(len(block),6)
                self.assertTrue(all(len(values)==4 for values in block.values()))

    def test_preserve_prior_benchmarks(self):
        a,b,c = self.scores["all"]
        self.assertAlmostEqual(a["glm"][3],1-108/284544)
        self.assertAlmostEqual(b["glm"][3],1-77/25050)
        self.assertAlmostEqual(c["glm"][3],633/819)
        self.assertAlmostEqual(c["tess"][3],468/819)
        self.assertEqual(self.data["value"]["windows"]["all"]["empty"],819)
        self.assertEqual(c["windows"][0],0)

    def test_reject_unpaired_scores(self):
        for field in ("n","images","current","better","worse","empty"):
            with self.subTest(field=field):
                v=copy.deepcopy(self.data)
                v["value"]["tess"]["75"][field]+=1
                self.assertRaises(ValueError,LIB["aggregate"],self.prose,v)

    def test_every_graph_has_eighteen_distinctly_labeled_series(self):
        for lang in ("zh-CN","en"):
            for suffix in ("","-mobile"):
                xml=ET.parse(B/f"six34-{lang}{suffix}.svg")
                labels=[x.text for x in xml.iter() if x.tag.endswith("}text")]
                for title in LIB["ENGINES"].values():
                    self.assertEqual(labels.count(title),3)
                self.assertIn("0.00%",labels)
                self.assertIn("77.29%",labels)
                self.assertIn("99.693%",labels)
