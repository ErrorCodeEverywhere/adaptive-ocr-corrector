"""Project files are data. Suggestions and verified feedback have different lifetimes."""
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import ProjectContext, review_document


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root/"memory.db"
        self.catalog = self.root/"catalog.json"
        self.catalog.write_text(json.dumps({"district":["Aetherion","Redvale"],
                                            "merchant":["Quillara"]}),encoding="utf8")
        self.m = ProjectContext("demo",self.db,engine="one")
        self.addCleanup(self.m.close)
        self.query = "Visit the district Aetherlon today."

    def test_cue_match_and_offsets(self):
        info=self.m.refresh(self.root)
        self.assertEqual((info["domain"],info["terms"]),("game",3))
        r=self.m.review(self.query)
        self.assertEqual(r.text,"Visit the district Aetherion today.")
        e,=r.edits
        self.assertEqual((r.raw[e.start:e.end],e.sources,e.cues),("Aetherlon",("catalog.json",),("district",)))
        self.assertEqual(self.m.describe()["confirmed"],0)
        self.assertEqual(self.m.review("Aetherlon today").edits,())
        self.assertEqual(self.m.review("District: Aetherlon").text,"District: Aetherion")

    def test_unrelated_files_and_private_values(self):
        (self.root/".env").write_text("token",encoding="utf8")
        (self.root/"other.txt").write_text("Unrelated",encoding="utf8")
        self.catalog.write_text(json.dumps({"district":["Aetherion","Key99","a@b","z/q"],
                                             "password":"ExampleSecret","author":"PrivateName"}))
        self.assertEqual(self.m.refresh(self.root)["terms"],1)
        for name in (".env","other.ini","../catalog.json",str(self.catalog)):
            with self.assertRaises((OSError,ValueError)):
                self.m.refresh(self.root,[name])

    def test_select_markdown_and_glossary(self):
        (self.root/"doc.md").write_text("Zerathim district route\nZerathim district label\n"
                                        "\x60\x60\x60\nDoSomething code\nDoSomething code2\n\x60\x60\x60\n",encoding="utf8")
        (self.root/"glossary.tsv").write_text("term\tcategory\nAetherion\tdistrict\n",encoding="utf8")
        self.m.refresh(self.root,["glossary.tsv","doc.md"])
        self.assertEqual(self.m.review("district Zerathin").text,"district Zerathim")
        self.assertEqual(self.m.review(self.query).edits[0].sources,("glossary.tsv",))

    def test_replace_and_invalid_refresh(self):
        self.m.refresh(self.root)
        self.catalog.write_text("{",encoding="utf8")
        with self.assertRaises(ValueError):
            self.m.refresh(self.root)
        self.assertIn("Aetherion",self.m.review(self.query).text)
        self.catalog.write_text('{"district":["Newton"]}',encoding="utf8")
        self.m.refresh(self.root)
        self.assertEqual(self.m.review(self.query).edits,())
        self.m.forget_sources()
        self.assertEqual(self.m.describe()["terms"],0)

    def test_shared_terms_and_isolated_feedback(self):
        self.m.refresh(self.root)
        with ProjectContext("demo",self.db,engine="two") as other:
            self.assertIn("Aetherion",other.review(self.query).text)
            label=self.m.learn("Aetherlon","Aetherlon",source="user",cues=["district"])
            self.assertEqual(self.m.review(self.query).text,self.query)
            self.assertIn("Aetherion",other.review(self.query).text)
            self.m.retract(label)
            self.assertIn("Aetherion",self.m.review(self.query).text)
            self.m.forget_sources()
            self.assertEqual(other.review(self.query).edits,())

    def test_project_isolation(self):
        self.m.refresh(self.root)
        with ProjectContext("other",self.db,engine="one") as other:
            self.assertEqual(other.describe()["terms"],0)
            self.assertEqual(other.review(self.query).edits,())

    def test_confirmed_word_outside_source(self):
        key=self.m.learn("Iceriun","Icerium",cues=["sample"],source="image")
        self.assertEqual(self.m.review("sample Iceriun").edits[0].basis,"confirmed")
        self.assertEqual(self.m.review("different Iceriun").edits,())
        self.m.retract(key)
        self.assertEqual(self.m.review("sample Iceriun").edits,())

    def test_cross_word_pattern_and_retraction(self):
        self.m.refresh(self.root)
        self.m.learn("lumlnary","luminary",cues=["district"],source="image")
        key=self.m.learn("vlsitor","visitor",cues=["district"],source="image")
        self.assertEqual(self.m.review(self.query).edits[0].basis,"transferred")
        self.m.retract(key)
        self.assertEqual(self.m.review(self.query).edits[0].basis,"project-context")

    def test_protected_identifiers_cannot_teach(self):
        self.m.refresh(self.root)
        for s in ("district Aetherlon01","district folder/Aetherlon","district Aetherlon_name"):
            self.assertFalse(self.m.review(s).edits)
        start=self.query.index("Aetherlon")
        self.assertEqual(self.m.review(self.query,protected_spans=[(start,start+9)]).text,self.query)
        self.assertEqual(self.m.review(self.query,protected_spans=[(0,start)]).edits,())

    def test_cross_line_context(self):
        self.m.refresh(self.root)
        self.assertEqual(self.m.review("district\nAetherlon").edits,())

    def test_conflicting_glossary(self):
        self.catalog.write_text('{"district":["Aetherion","Aetherfon"]}',encoding="utf8")
        self.m.refresh(self.root)
        row=self.m.review(self.query)
        self.assertEqual(row.edits,())
        self.assertTrue(row.conflicts)

    def test_chinese_and_mixed(self):
        self.catalog.write_text(json.dumps({"车站":["花涧广场"],"仪器":["ThermoBridge"]}),encoding="utf8")
        self.m.refresh(self.root)
        result=self.m.review("当前车站花润广场。查找仪器TheraoBridge。")
        self.assertEqual(result.text,"当前车站花涧广场。查找仪器ThermoBridge。")
        self.assertEqual(len(result.edits),2)

    def test_prevent_ordinary_phrase_merge(self):
        self.catalog.write_text('{"context":["within","multiple"]}',encoding="utf8")
        self.m.refresh(self.root)
        text="Multiple tests with an existing context"
        self.assertEqual(self.m.review(text).text,review_document(text).text)

    def test_standalone_no_database(self):
        args=[sys.executable,"-I","-B",str(SCRIPTS/"project.py"),"-","--root",str(self.root),"--project","map"]
        output=json.loads(subprocess.check_output(args,input=self.query.encode(),cwd=self.root))
        self.assertEqual(output["result"]["text"],"Visit the district Aetherion today.")
        self.assertEqual(output["profile"]["confirmed"],0)


if __name__=="__main__":
    unittest.main()
