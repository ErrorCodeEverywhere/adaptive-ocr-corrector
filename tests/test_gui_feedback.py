"""Project vocabulary and feedback through the real local session."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
from wizard import Session
from learning import display_name, project_id
from adaptive_ocr import Corrector
from adaptive_ocr.database import snapshot


class LearningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.db = self.data/"learning.sqlite3"
        self.session = Session(self.data)
        self.project = "中文项目 A"

    def call(self, action, **options):
        return self.session.route("learning/"+action, {"project":self.project, **options})

    def change(self, action, **options):
        return self.call(action, revision=self.call("list")["revision"], **options)

    def preview(self, s):
        return self.call("review",text=s)["preview"]

    def learn(self, raw="MISQ", actual="MISO", cue="soybean"):
        return self.change("confirm", raw=raw, actual=actual, cues=[cue])

    def test_no_save_on_review(self):
        self.assertEqual(self.preview("The optional arqument is missing."),"The optional argument is missing.")
        self.assertEqual(self.preview("火腿 HOM"), "火腿 HAM")
        self.assertFalse(self.db.exists())

    def test_context_and_boundaries(self):
        self.learn()
        self.assertEqual(self.preview("A soybean MISQ recipe."), "A soybean MISO recipe.")
        for t in ("Another MISQ sample", "soybean\nMISQ", "soybean\tMISQ",
                  "soybean A123 MISQ", "soybean  MISQ", "soybean one two MISQ"):
            self.assertEqual(self.preview(t),t)
        self.assertEqual(self.preview("soybean dry MISQ"),"soybean dry MISO")

    def test_keep_and_undo(self):
        t = "The optional arqument is missing."
        item=self.learn("arqument","arqument","optional")["history"][0]
        self.assertEqual(self.preview(t),t)
        self.change("undo",id=item["id"])
        self.assertEqual(self.preview(t),t.replace("arqument","argument"))
        self.assertEqual(snapshot(self.db)["pending"],1)

    def test_one_observation_is_not_repeated(self):
        self.learn()
        self.assertRaises(ValueError,self.learn)
        self.assertRaises(ValueError,self.learn,"MISQ","MIST")
        self.assertEqual(len(self.call("list")["history"]),1)

    def test_real_words_are_review_only(self):
        self.learn("sensor","sender","should")
        r=self.call("review",text="A sensor should work.")
        self.assertEqual(r["preview"],r["input"])
        self.assertEqual(r["words"][1]["target"],"sender")
        self.assertEqual(r["words"][1]["source"],"check-word")

    def test_project_round_trip(self):
        for name in ("实验 01","Café","alpha","Alpha","abc-123","ui.test","a_b"):
            self.assertEqual(display_name(project_id(name)),name)
        for value in (None, " ", ".", "/", "a@b", "a/b", "C:\\temp"):
            self.assertRaises(ValueError,project_id,value)

    def test_scope_restart_and_original_retention(self):
        self.learn()
        self.session=Session(self.data)
        self.assertIn(self.project,self.call("list")["projects"])
        self.assertEqual(self.preview("soybean MISQ"),"soybean MISO")
        other=self.call("create", project="other")
        self.assertEqual(other["history"],[])
        self.assertEqual(self.call("review",project="other",text="soybean MISQ")["preview"],"soybean MISQ")
        key=self.call("list")["history"][0]["id"]
        self.assertRaises(ValueError,self.call,"undo",project="other",revision=other["revision"],id=key)
        self.assertEqual(self.preview("soybean MISQ"),"soybean MISO")

    def test_conflict_does_not_silently_pick_one(self):
        self.learn()
        self.learn("MISQ","MIST","water")
        r=self.call("review",text="soybean MISQ water")
        self.assertEqual(r["words"][1]["source"],"conflict")
        self.assertEqual(r["input"],r["preview"])

    def test_cannot_learn_protected_or_empty(self):
        t="A104 C:/var http://example.com code_name u@example.com"
        self.assertFalse(self.call("review",text=t)["words"])
        for name in ("a32","a-b1","a_b","someone@example.com","https://host","two words","👤"):
            self.assertRaises(ValueError,self.learn,name)
            self.assertRaises(ValueError,self.learn,"MISQ",name)
        for cue in ("q","  ","file_123","a@b","x"*65):
            self.assertRaises(ValueError,self.learn,"MISQ","MISO",cue)
        self.assertFalse(self.db.exists())

    def test_persist_only_label_and_chosen_cues(self):
        self.preview("NeverSaveTheWholeSentence soybean MISQ private.")
        self.learn()
        self.assertNotIn(b"NeverSaveTheWholeSentence",self.db.read_bytes())
        with Corrector(project_id(self.project),self.db) as model:
            self.assertEqual(model.inspect()["confirmed"],1)
            self.assertEqual(model.correct("MISQ",context="soybean").text,"MISO")
        self.assertEqual(snapshot(self.db,self.data/"copy.db")["confirmed"],1)

    def test_unicode_offsets(self):
        t="🙂  soybean MISQ."
        row=self.call("review",text=t)["words"][-1]
        self.assertEqual(t[row["start"]:row["end"]],"MISQ")

    def test_only_manual_terms_are_exported(self):
        self.learn()
        self.change("term", terms={"LUMEN":{"variants":["LUMEM"],"cues":["lamp"]}})
        state=self.call("list")
        self.assertEqual(list(state["terms"]),["LUMEN"])
        self.assertEqual(state["terms"]["LUMEN"]["variants"],["LUMEM"])
        self.assertNotIn("soybean",json.dumps(state["terms"]))
        self.assertEqual(self.preview("lamp LUMEM"),"lamp LUMEN")
        self.change("term",original="LUMEN",terms={"LUMEN":{"cues":["lamp"],"variants":["LUMEM"],"exclude":["demo"]}})
        self.assertEqual(self.preview("demo lamp LUMEM"),"demo lamp LUMEM")
        self.change("delete",original="LUMEN")
        self.assertEqual(self.preview("lamp LUMEM"),"lamp LUMEM")
        self.change("import",terms=state["terms"])
        self.assertEqual(self.preview("lamp LUMEM"),"lamp LUMEN")

    def test_exclusion_overrides_feedback(self):
        self.learn()
        self.change("term",terms={"MISO":{"variants":["MISQ"],"cues":["soybean"],"exclude":["sample"]}})
        self.assertEqual(self.preview("sample MISQ soybean"),"sample MISQ soybean")

    def test_failed_import_rolls_back_every_entry(self):
        self.change("term",terms={"LUMEN":{"cues":["light"]}})
        before=self.call("list")
        conflict={"MISO":{"cues":["soybean"]},"LUMEN":{"cues":["lamp"]}}
        self.assertRaises(ValueError,self.change,"import",terms=conflict)
        self.assertEqual(before,self.call("list"))
        for entries in (None,{},{"<tag>":{"cues":["xx"]}},{"A":{"cues":["ok"],"unsafe":True}},
                        {"A":{"variants":["url/file"],"cues":["ok"]}}):
            self.assertRaises(ValueError,self.change,"import",terms=entries)
            self.assertEqual(before,self.call("list"))

    def test_stale_second_window_cannot_overwrite(self):
        other=Session(self.data)
        state=self.call("list")
        self.learn()
        self.assertRaises(ValueError,other.route,"learning/term",dict(project=self.project,
            revision=state["revision"],terms={"test":{"cues":["lamp"]}}))
        self.assertEqual(len(self.call("list")["history"]),1)

    def test_concurrent_confirmation_is_applied_once(self):
        state=self.call("create")
        barrier=Barrier(2)
        def confirm(_):
            s=Session(self.data)
            barrier.wait(timeout=15)
            try:
                s.route("learning/confirm",dict(project=self.project,revision=state["revision"],
                                               raw="MISQ",actual="MISO",cues=["soybean"]))
                return 1
            except ValueError:
                return 0
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(confirm,range(2))),1)
        self.assertEqual(snapshot(self.db)["confirmed"],1)
