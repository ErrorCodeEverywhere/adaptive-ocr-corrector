"""Public numeric safety boundaries; all examples use literal expected readings."""
import json
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from io import TextIOWrapper, BytesIO, StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import audit_value, quantity_spans, Corrector, OCR, image_cli


class ValueTests(unittest.TestCase):
    def test_sign_and_decimal_disagreements(self):
        for a,b,why in [("-3.14","3.14","sign"), ("−3.14","+3.14","sign"),
                        ("3.14","314","separator"), ("1.23","12.3","separator"),
                        ("12.5","13.5","digits"), ("1,200","1.200","separator"),
                        ("1.1e-3","1.1e+3","exponent"), ("12 mW","12 MW","unit-case"),
                        ("-5 °C","-5 °F","unit"), ("1 m²","1 m³","unit"),
                        ("12.0 ± 0.5","12.0 ± 0.2","tolerance"),
                        ("€10.02","$10.02","currency"), ("≤ 3%","≥ 3%","relation")]:
            with self.subTest(a=a,b=b):
                result=audit_value(a, readings=[b,b])
                self.assertEqual((result.raw,result.text,result.alternative),(a,a,b))
                self.assertTrue(result.review_required)
                self.assertIn(why,result.warnings)

    def test_alternative_is_never_invented(self):
        self.assertIsNone(audit_value("10 V",readings=["10V","10V"]).alternative)
        self.assertIsNone(audit_value("314",readings=["3.14","31.4"]).alternative)
        self.assertIsNone(audit_value("314",readings=["3.14"]).alternative)
        self.assertIsNone(audit_value("12 mW",readings=["12 MW","12 MW"],expected_unit="mW").alternative)

    def test_consensus_cannot_override_constraints(self):
        checked=audit_value("314 MW",readings=["314 MW"]*2,expected_unit="mW",decimal_places=2)
        self.assertEqual(checked.text,"314 MW")
        self.assertIn("unexpected-decimals",checked.warnings)
        self.assertIn("unexpected-unit",checked.warnings)
        self.assertEqual(audit_value("1.200,50 V",readings=["1.200,50 V"],expected_unit="V",
                                     decimal_places=2,decimal_mark=",").status,"consistent")
        self.assertIn("unexpected-decimals",audit_value("3.0",decimal_places=0).warnings)

    def test_no_float_rounding_or_inference(self):
        value="  +000129.00700 kg/m³\n"
        out=audit_value(value,readings=[value.strip()],expected_unit="kg/m³",decimal_places=5)
        self.assertEqual((out.raw,out.text,out.status),(value,value,"consistent"))
        self.assertFalse(out.review_required)
        self.assertEqual(audit_value("3.14").status,"unchecked")
        for s in ["","10.20.30","9e-","3.2\n4.5","123 apples and pears"]:
            self.assertTrue(audit_value(s,readings=[s,s]).review_required)

    def test_only_corroborated_literal_notation(self):
        for a,b in [(r"4 $ \Omega $","4 Ω"),(r"-3 $ ^{\circ} C $","-3 °C"),
                    (r"3.00 m $ ^{2} $","3.00 m²"),(r"4 $ \pm $0.3","4 ± 0.3"),
                    (r"4 $ \times10^{6} $","4 × 10⁶")]:
            self.assertEqual(audit_value(a).text,a)
            result=audit_value(a,readings=[b])
            self.assertEqual((result.raw,result.text,result.status),(a,b,"rendered"))
            self.assertTrue(result.review_required)
        raw=r"3.0 $ \unknown{4} $"
        self.assertEqual(audit_value(raw,readings=[raw,raw]).text,raw)

    def test_field_validation(self):
        for kwargs in ({"decimal_places":True},{"decimal_places":-1},{"decimal_places":19},
                       {"expected_unit":123},{"expected_unit":" "},{"decimal_mark":";"},
                       {"readings":"4.5"},{"readings":[None]},{"readings":["3"]*3}):
            self.assertRaises(ValueError,audit_value,"314",**kwargs)

    def test_spans_can_protect_a_text_review(self):
        s="Range ≤ 3.14 mW and -6.10e-3 kg/m³ or €1,000.50."
        bounds=quantity_spans(s)
        self.assertEqual([s[a:b] for a,b in bounds],["≤ 3.14 mW","-6.10e-3 kg/m³","€1,000.50"])
        with Corrector("values") as c:
            self.assertEqual(c.correct_text(s,protected_spans=bounds).text,s)

    def test_flags_require_value_mode(self):
        for args in (["--unit","V"],["--decimals","2"],["--value","--text"],
                     ["--value","--cells"],["--value","--max-retries","3"]):
            with patch.object(sys,"argv",["adaptive-ocr-image"]+args), redirect_stderr(StringIO()):
                self.assertRaises(SystemExit,image_cli.main)


@unittest.skipUnless(all(find_spec(x) for x in ("cv2","PIL","numpy")), "Optional image dependencies")
class FieldImageTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.image=np.full((38,196,3),255,np.uint8)

    def make(self,*outputs):
        answers=iter(outputs)
        self.calls=[]
        class Engine:
            def read_region(_,frame,plan):
                self.calls.append((plan.selected,frame.shape))
                result=next(answers)
                if isinstance(result,Exception):
                    raise result
                raw,stop=result if isinstance(result,tuple) else (result,"stop")
                return SimpleNamespace(raw=raw,finish_reason=stop,warnings=())
        return OCR(Engine())

    def test_field_retries(self):
        reader=self.make("314","3.14","3.14")
        value=reader.read_value(self.image,decimal_places=2)
        self.assertEqual((value.text,value.alternative),("314","3.14"))
        self.assertEqual(self.calls,[("enlarge",(38,196,3)),("direct",(162,636,3)),("direct",(200,832,3))])

    def test_no_calls_on_invalid_options(self):
        reader=self.make()
        for kwargs in ({"max_retries":True},{"max_retries":3},{"protected_boxes":[(0,0,2,4)]},
                       {"decimal_places":-1},{"expected_unit":"$"}):
            self.assertRaises(ValueError,reader.read_value,self.image,**kwargs)
        self.assertEqual(self.calls,[])

    def test_truncated_and_failed_readings(self):
        for second in (RuntimeError("offline"),("3.14","length")):
            value=self.make("314",second,"3.14").read_value(self.image)
            self.assertTrue(value.review_required)
            self.assertEqual(value.text,"314")
            self.assertIsNone(value.alternative)
        self.assertEqual(self.make("3.14").read_value(self.image,max_retries=0).status,"unchecked")

    def test_json_cli_keeps_original(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"value.png"
            Image.fromarray(self.image).save(path)
            buf=TextIOWrapper(BytesIO(),encoding="utf8")
            argv=["adaptive-ocr-image",str(path),"--value","--unit","mW","--decimals","2"]
            with patch.object(image_cli,"_reader",return_value=self.make("4.12 MW","4.12 mW","4.12 mW")), \
                 patch.object(sys,"argv",argv),redirect_stdout(buf):
                image_cli.main()
            out=json.loads(buf.buffer.getvalue())
            self.assertEqual(out["text"],"4.12 MW")
            self.assertEqual(out["alternative"],"4.12 mW")
            self.assertIn("unexpected-unit",out["warnings"])
