"""Safety regressions for the optional guarded project reviewer."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import ProjectContext


class GuardedLearningTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root/"demo.sqlite"
        self.ctx = ProjectContext("example",self.db,engine="example")
        self.addCleanup(self.ctx.close)

    def test_preserve_valid_word(self):
        self.ctx.learn("you","your",cues=["folder"],source="image")
        raw = "The folder you selected."
        self.assertNotEqual(self.ctx.review(raw).project_text,raw)
        result = self.ctx.review(raw,guarded=True)
        self.assertEqual(result.text,raw)
        self.assertFalse(result.edits)
        self.assertEqual(result.conflicts[0]["reason"],"valid-word-or-identifier")
        self.assertEqual(result.conflicts[0]["candidates"],("your",))

    def test_case_is_not_a_spelling_error(self):
        (self.root/"terms.txt").write_text("sqlite database\n",encoding="utf8")
        self.ctx.refresh(self.root)
        raw = "SQLite database"
        self.assertEqual(self.ctx.review(raw,guarded=True).text,raw)

    def test_withheld_change_locks_original_and_preserves_offsets(self):
        (self.root/"catalog.json").write_text(
            json.dumps({"district":["Aetherion"]}),encoding="utf8")
        self.ctx.refresh(self.root)
        raw = "Visit the district Aetherlon today."
        x = self.ctx.review(raw,guarded=True)
        self.assertEqual((x.project_text,x.text),(raw,raw))
        c, = x.conflicts
        self.assertEqual(c["reason"],"unconfirmed-name")
        self.assertEqual(raw[c["start"]:c["end"]],"Aetherlon")

    def test_confirmation_survives_reopen_and_retract(self):
        raw = "Open the district Aetherlon."
        ident = self.ctx.learn("Aetherlon","Aetherion",cues=["district"],source="user")
        with ProjectContext("example",self.db,engine="example") as other:
            self.assertEqual(other.review(raw,guarded=True).project_text,raw.replace("lon","ion"))
            other.retract(ident)
        self.assertEqual(self.ctx.review(raw,guarded=True).project_text,raw)
        self.assertEqual(self.ctx.describe()["confirmed"],0)

    def test_scope_protection_and_nonmatching_cues(self):
        self.ctx.learn("Aetherlon","Aetherion",cues=["district"],source="image")
        query = "district Aetherlon"
        self.assertEqual(self.ctx.review(query,protected_spans=[(9,18)],guarded=True).text,query)
        self.assertEqual(self.ctx.review("Archive Aetherlon",guarded=True).project_text,"Archive Aetherlon")
        for name,engine in [("other","example"),("example","other")]:
            with ProjectContext(name,self.db,engine=engine) as other:
                self.assertEqual(other.review(query,guarded=True).project_text,query)

    def test_wrong_but_plausible_confirmation_not_infallible(self):
        # A matching cue can still refer to a legitimate second spelling.
        text = "relay azuren"
        self.ctx.learn("azuren","azurem",cues=["relay"],source="image")
        self.assertEqual(self.ctx.review(text,guarded=True).raw,text)
        self.assertEqual(self.ctx.review(text,guarded=True).project_text,"relay azurem")

    def test_bool_only(self):
        with self.assertRaises(ValueError):
            self.ctx.review("Test",guarded="yes")

    def test_skill_entry_point(self):
        (self.root/"catalog.json").write_text('{"district":["Aetherion"]}',encoding="utf8")
        text="Visit the district Aetherlon today."
        cmd=[sys.executable,"-I","-B","-X","utf8",
             str(ROOT/"skills/ocr-context-corrector/scripts/project.py"),
             "-","--project","demo","--root",str(self.root),"--guarded","--active-transfer"]
        result=json.loads(subprocess.check_output(cmd,input=text.encode("utf8")))
        self.assertEqual(result["result"]["project_text"],text)
        self.assertTrue(result["result"]["conflicts"])

class LearningChartTests(unittest.TestCase):
    def test_counts_and_pairing(self):
        import runpy
        import xml.etree.ElementTree as ET
        b=ROOT/'benchmarks'
        funcs=runpy.run_path(str(b/'learning.py'))
        data=json.loads((b/'learning.json').read_bytes())
        funcs['validate'](data)
        for mobile in (True,False):
            for zh in (True,False):
                root=ET.fromstring(funcs['chart'](data,zh,mobile))
                bars={x.get("id"):float(x.get("width")) for x in root.iter()
                      if x.tag.endswith("rect") and x.get("id")}
                self.assertEqual(len(bars),18)
                span=(528-16-151)/3-10 if mobile else (1000-30-260)/3-10
                for group in funcs["SETS"]:
                    for engine in funcs["MODELS"]:
                        row=data[group][engine]
                        for mode in ("B","E","G"):
                            self.assertAlmostEqual(bars[f"{group}-{engine}-{mode}"]/span,
                                                   funcs["accuracy"](row,mode),places=6)
        data["natural"]["glm"]["steps"][-1]=500
        with self.assertRaises(ValueError):
            funcs["validate"](data)
