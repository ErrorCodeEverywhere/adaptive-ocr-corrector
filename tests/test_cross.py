"""Cross-engine checks must never choose an answer on a user's behalf."""
from dataclasses import replace
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from importlib.util import find_spec
from io import TextIOWrapper, BytesIO, StringIO
import json
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/ocr-context-corrector/scripts'))
from adaptive_ocr import OCR, audit_value, compare_values, image_cli


def repeated(s):
    return audit_value(s,readings=[s,s])


class CrossTests(unittest.TestCase):
    def test_either_direction_preserves_primary(self):
        a,b=repeated("314"),repeated("3.14")
        for left,right in [(a,b),(b,a)]:
            x=compare_values(left,right)
            self.assertIs(x.primary,left)
            self.assertIs(x.secondary,right)
            self.assertTrue(x.review_required)
            self.assertEqual(x.differences,("separator",))
            self.assertEqual(x.suggestion,right.text)
            self.assertEqual(x.status,"conflict")
            self.assertEqual(x.priority,"high")
            self.assertEqual(x.secondary_support,2)
            self.assertFalse(left.review_required)

    def test_case_exponent_and_sign(self):
        for left,right,why in [("-6 V","6 V","sign"),("5 MW","5 mW","unit-case"),
                                ("2.1e-3","2.1e+3","exponent"),("≤ 3","≥ 3","relation")]:
            x=compare_values(repeated(left),repeated(right))
            self.assertIn(why,x.differences)
            self.assertEqual(x.primary.text,left)

    def test_same_string_cannot_clear_existing_review(self):
        a=audit_value("314",readings=["3.14","314"])
        result=compare_values(a,repeated("314"))
        self.assertTrue(result.review_required)
        self.assertIn("disagreement",result.primary.warnings)
        self.assertNotEqual(result.priority,"low")

    def test_unreliable_evidence_never_becomes_a_suggestion(self):
        a=repeated("99")
        for other in [audit_value("9.9"),audit_value("9.9",readings=["9","9.9"]),
                      repeated("not a field"),audit_value("9.9",readings=["9.9"],decimal_places=2),
                      replace(repeated("9.9"),warnings=("retry-failed",)),
                      replace(repeated("99"),warnings=("incomplete-first",))]:
            x=compare_values(a,other)
            self.assertIsNone(x.suggestion)
            self.assertIn(x.status,("inconclusive","unavailable"))

    def test_spacing_is_separate(self):
        result=compare_values(repeated("3 mA"),repeated("3mA"))
        self.assertEqual(result.status,"spacing")
        self.assertFalse(result.review_required)
        self.assertIsNone(result.suggestion)

    def test_no_self_check(self):
        x=repeated("3.14")
        self.assertRaises(ValueError,compare_values,x,x)
        self.assertRaises(ValueError,compare_values,"3.14",x)

    def test_cross_cli_validation(self):
        for extra in ([],["--value"],["--engine","glm-ocr","--value"]):
            with patch.object(sys,"argv",["adaptive-ocr-image","--cross-check"]+extra),redirect_stderr(StringIO()):
                self.assertRaises(SystemExit,image_cli.main)

    def test_overview_keeps_metrics_and_prose_separate(self):
        folder=ROOT/"benchmarks"
        def load(name):
            return json.loads((folder/name).read_bytes())
        render=runpy.run_path(str(folder/"overview33.py"))
        data=render["aggregate"](load("independent.json"),load("schedule31.json"),load("values32.json"))
        en,table,numeric=data["all"]
        self.assertEqual(len(en),6)
        self.assertAlmostEqual(en["glm"][2],1-108/284544)
        self.assertAlmostEqual(table["glm"][2],1-77/25050)
        self.assertAlmostEqual(numeric["glm"][2],633/819)
        self.assertAlmostEqual(numeric["tess"][2],468/819)
        self.assertIn("exact field match",render["chart"](data,False,False))


@unittest.skipUnless(all(find_spec(x) for x in ("cv2","PIL","numpy")),"Optional image libraries")
class CrossImageTests(unittest.TestCase):
    def reader(self,backend,text):
        class Engine:
            def read_region(self,frame,plan):
                return SimpleNamespace(raw=text,finish_reason="stop",warnings=())
        engine=Engine()
        engine.backend=backend
        return OCR(engine)

    def test_same_profile_and_protected_data_rejected(self):
        a=self.reader("one","3.14")
        self.assertRaises(ValueError,a.cross_check_value,"unused",a)
        self.assertRaises(ValueError,a.cross_check_value,"unused",self.reader("one","3.14"))
        self.assertRaises(ValueError,a.cross_check_value,"unused",self.reader("two","3.14"),
                          protected_boxes=[(1,2,3,4)])

    def test_cli_primary_and_readonly_contract(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sample.png"
            Image.new("RGB",(100,35),"white").save(path)
            for engine in ("tesseract-js","glm-ocr"):
                argv=["adaptive-ocr-image",str(path),"--value","--cross-check","--engine",engine,
                      "--port","8080","--module-dir","example","--language-file","example"]
                out=TextIOWrapper(BytesIO(),encoding="utf8")
                with patch.object(sys,"argv",argv),redirect_stdout(out), \
                     patch.object(OCR,"vision",return_value=self.reader("glm-ocr","3.14")), \
                     patch.object(OCR,"tesseract_js",return_value=self.reader("tesseract-js","314")):
                    image_cli.main()
                x=json.loads(out.buffer.getvalue())
                self.assertEqual(x["status"],"conflict")
                self.assertEqual(x["primary"]["text"],"314" if engine=="tesseract-js" else "3.14")
                self.assertNotEqual(x["primary"]["text"],x["secondary"]["text"])
