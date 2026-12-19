"""Audit paired measurements without modifying the original OCR or feedback."""
from importlib.util import find_spec
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import Corrector, Pipeline, evaluate_stages, preprocess_image
from adaptive_ocr.evaluation import _distance

RAW = "The optional arqument is missing."
GOOD = RAW.replace("arqument", "argument")


class StageEvaluation(unittest.TestCase):
    def test_minimum_path_against_scalar_dynamic_program(self):
        samples = ["".join(s) for n in range(5) for s in product("ab", repeat=n)]
        for ref, text in product(samples, repeat=2):
            prior = list(range(len(ref)+1))
            for i, ch in enumerate(text, 1):
                row = [i]
                for j, target in enumerate(ref, 1):
                    row.append(min(row[-1]+1, prior[j]+1, prior[j-1]+(ch!=target)))
                prior = row
            distance, slots = _distance(ref, text, align=True)
            self.assertEqual((distance, sum(slots.values())), (prior[-1], prior[-1]), (ref, text))

    def test_fixes_and_regressions_do_not_cancel(self):
        result = evaluate_stages(dict(raw="xbc", general="abx", project="abc"), "abc")
        raw, changed, final = result.stages
        self.assertIsNone(raw.delta_pp)
        self.assertEqual((changed.changes, changed.fixed, changed.introduced, changed.delta_pp), (2,1,1,0))
        self.assertEqual((final.accuracy_pct, final.errors, final.fixed, final.introduced), (100,0,1,0))

    def test_insertions_deletions_and_negative_accuracy(self):
        a,b,c = evaluate_stages(dict(raw="", reading="aaaxy", preview="xy"), "xy").stages
        self.assertEqual((a.errors, b.errors, b.changes), (2,3,5))
        self.assertEqual((b.fixed,b.introduced,b.accuracy_pct), (2,3,-50))
        self.assertEqual((c.fixed, c.introduced), (3,0))

    def test_unicode_whitespace_and_case(self):
        r = evaluate_stages(dict(raw="e\u0301 \t猫\nA!", general="é猫a?"), "é猫A!")
        self.assertEqual((r.reference_chars, r.stages[0].errors, r.stages[1].introduced), (4,0,2))
        self.assertRaises(ValueError, evaluate_stages, dict(raw="abc"), " \t")
        self.assertRaises(ValueError, evaluate_stages, dict(raw="x"*12001))
        self.assertRaises(ValueError, evaluate_stages, {})

    def test_without_reference_is_not_a_perfect_score(self):
        rows = Pipeline().evaluate_result({"raw":"bad","text":RAW}).report.stages
        self.assertEqual([s.stage for s in rows], ["raw","reading","general"])
        self.assertEqual(rows[-1].changes, 1)
        for s in rows:
            self.assertIsNone(s.accuracy_pct)
            self.assertIsNone(s.errors)
            self.assertIsNone(s.fixed)

    def test_project_effect_both_directions_without_learning(self):
        with Corrector("demo") as c:
            c.learn("MISQ","MISO",cues=["soybean"],source="user")
            before = c.inspect()
            pipe = Pipeline(lambda _: self.fail("Unexpected OCR call"), corrector=c)
            for ref, counts in [("soybean MISO",(1,0)), ("soybean MISQ",(0,1))]:
                run = pipe.evaluate_result("soybean MISQ", ref, format="text")
                row = run.report.stages[-1]
                self.assertEqual(row.stage, "project")
                self.assertEqual((row.fixed,row.introduced), counts)
                self.assertIn("general_only",run.report.timings_ms)
                self.assertNotIn("ocr",run.report.timings_ms)
            protected = pipe.evaluate_result(RAW, RAW, format="text", protected_spans=iter([(13,21)]))
            self.assertTrue(all(s.errors==0 for s in protected.report.stages))
            self.assertEqual(before, c.inspect())

    def test_callback_does_not_receive_the_reference(self):
        calls = []
        p = Pipeline(lambda v: calls.append(v) or RAW, preprocessing=False, correction=False)
        self.assertRaises(ValueError,p.evaluate,"a.pdf","   ")
        self.assertRaises(ValueError,p.evaluate,"a.pdf",GOOD,compare_direct=True)
        self.assertRaises(TypeError,p.evaluate,"a.pdf",GOOD,compare_direct=1)
        run = p.evaluate("a.pdf", "private text")
        self.assertEqual(calls,["a.pdf"])
        self.assertEqual(len(run.report.stages),1)
        self.assertIsNone(run.direct)
        self.assertNotIn("private",json.dumps(run.report.to_dict()))

    @unittest.skipUnless(all(find_spec(k) for k in ("cv2","numpy","PIL")), "Image extras")
    def test_explicit_pair_uses_same_callback_and_original_pixels(self):
        import numpy as np
        image = np.zeros((40,70,3),np.uint8)
        calls = []
        def reader(frame):
            calls.append(frame.shape)
            self.assertFalse(frame[frame.shape[0]//2,frame.shape[1]//2].any())
            frame[:] = 127
            return "xyz" if frame.shape==image.shape else "abc"
        pipe = Pipeline(reader, preprocessing="enlarge")
        run = pipe.evaluate(image, "abc", compare_direct=True)
        self.assertEqual(calls,[(144,204,3),image.shape])
        self.assertEqual((run.direct.raw,run.result.text),("xyz","abc"))
        self.assertEqual(run.report.stages[1].fixed,3)
        self.assertEqual(set(run.report.timings_ms),{"direct_ocr","preprocess","ocr","postprocess"})
        self.assertNotIn("direct_ocr",run.result.timings_ms)
        self.assertFalse(image.any())
        self.assertRaises(ValueError,pipe.evaluate,preprocess_image(image),compare_direct=True)

    def test_offline_cli_and_utf8_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            ref = Path(tmp)/"target.txt"
            ref.write_text(GOOD, encoding="utf-8-sig")
            cmd = [sys.executable,"-I","-S","-B",str(SCRIPTS/"pipeline.py"),"correct","-","--reference",str(ref)]
            p = subprocess.run(cmd, input=RAW.encode(), capture_output=True, check=True)
            scores = json.loads(p.stdout)["evaluation"]["stages"]
            self.assertEqual([s["errors"] for s in scores], [1,0])
            p = subprocess.run(cmd+["--text"],input=RAW.encode(),capture_output=True)
            self.assertNotEqual(p.returncode,0)

    def test_desktop_report_is_read_only(self):
        sys.path.insert(0,str(ROOT/"installer"))
        from wizard import Session
        with tempfile.TemporaryDirectory() as tmp, patch("wizard.recommend",return_value="light"):
            s = Session(Path(tmp),discover=False)
            r = s.route("learning/review",dict(text=RAW))
            self.assertGreaterEqual(r["review_ms"],r["general_ms"])
            out = s.route("evaluate",dict(reading=RAW, general=r["general"], project=r["preview"], reference=GOOD))
            self.assertEqual(out["stages"][1]["fixed"],1)
            self.assertNotIn(GOOD,json.dumps(out))
            self.assertEqual(s.route("evaluate",dict(direct="",prepared="ab",reference="ab"))["stages"][1]["fixed"],2)
            self.assertRaises(ValueError,s.start,["auto"],b"png",compare=True)
            self.assertFalse(list(Path(tmp).iterdir()))
