"""Field guards and bounded same-engine processing for small screenshots."""
from pathlib import Path
from importlib.util import find_spec
from unittest.mock import patch
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCRLine, ImageResult
from adaptive_ocr.panel import _choice, _targets, _label, review_panel, _restore


def proposed(source, text, *, score=.93, second=None, support=.99, code=False):
    rows=[{"rec_text":s, "rec_score":support} for s in (text, second or text)]
    return _choice(source, score, rows, code)


class Tests(unittest.TestCase):
    def test_no_glyph_guess_or_sign_reversal(self):
        src="Depth: -47.28 mm"
        for alt in ("Depth: 47.28 mm", "Depth: +47.28 mm","Depth: -472.8 mm",
                    "Depth: -45.88 mm", "Count: -47.28 mm","Depth: -47.28 kg"):
            self.assertEqual(proposed(src, alt),src)

    def test_preserve_compound_notation(self):
        for text in ("1E-03 V","1,000.00 V","2-5 V","3/8 V"):
            raw="Supply: "+text
            self.assertEqual(proposed(raw,"Supply: 25 V"),raw)

    def test_missing_point_needs_agreement(self):
        raw="Supply: 3247 mV"
        clean="Supply: 32.47 mV"
        self.assertEqual(proposed(raw,clean),clean)
        self.assertEqual(proposed(raw,clean,second="Supply: 324.7 mV"),raw)
        self.assertEqual(proposed(raw,clean,score=.99),raw)
        self.assertEqual(proposed(raw,"Supply: 3.247 mV"),raw)

    def test_critical_unit_cases(self):
        self.assertEqual(proposed("Charge: 10 ms","Charge: 10 mS"),"Charge: 10 ms")
        self.assertEqual(proposed("Load: 250 mW","Load: 250 MW"),"Load: 250 mW")
        self.assertEqual(proposed("Rate: 8 mV","Rate: 8 nV",support=.91),"Rate: 8 mV")
        self.assertEqual(proposed("Rate: 8 mV","Rate: 8 nV",score=.997),"Rate: 8 mV")
        self.assertEqual(proposed("Rate: 8 mV","Rate: 8 nV",second="Rate: 8 mV"),"Rate: 8 mV")
        self.assertEqual(proposed("Rate: 8 nV","Rate: 8 mV"),"Rate: 8 mV")

    def test_weak_id_double_check(self):
        src="Lot: BZ-188"
        self.assertEqual(proposed(src,"Lot: BZ-108",code=True),"Lot: BZ-108")
        self.assertEqual(proposed(src,"Lot: BZ-108",second="Lot: BZ-188",code=True),src)
        self.assertEqual(proposed(src,"Lot: BZ-300",code=True),src)
        self.assertEqual(proposed(src,"Lot: DZ-188",code=True,support=.93),src)
        self.assertEqual(proposed("Lot: ZP-23","Lot: ZP-25",code=True,score=.99),"Lot: ZP-23")

    def test_spacing_and_label_guard(self):
        self.assertEqual(_label("DeviceID"),"Device ID")
        self.assertEqual(_label("level1"),"level1")
        self.assertEqual(_label("Leve1"),"Level")
        self.assertEqual(proposed("Load: 2.3 V","Loed: 2.3 V"),"Load: 2.3 V")
        self.assertEqual(proposed("Rate; 2.2 Hz","Rate: 2.2 Hz"),"Rate: 2.2 Hz")

    def test_multiple_quantities_and_integer_index(self):
        def lines(*texts):
            return [SimpleNamespace(text=s)for s in texts]
        self.assertIsNone(_targets(lines("Type: AA-44","Load: 11 kN","Temp: 12 K")))
        self.assertEqual(_targets(lines("Batch: AA-44","Load: 11 kN","Index: 6")),(0,1))
        self.assertIsNone(_targets(lines("Lot: AA-10","Lot: AA-11","Length: 0.4 m")))


@unittest.skipUnless(find_spec("cv2") and find_spec("numpy"), "image extras")
class PixelTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame=np.full((48,150,3),252,np.uint8)
        self.frame[5:32:2,16:110:3,:]=10
        self.frame[4:30:2,15:120:3,0]=0
        lines=(OCRLine("Lot: FE-402",(3,3,120,16),.998),
               OCRLine("Rate: -62.34 kg",(3,22,109,38),.92))
        text="\n".join(l.text for l in lines)
        self.first=ImageResult(text,text,None,lines,None,False,())

    def test_packaged_filter_and_grayscale_fallback(self):
        frame=self.frame.copy()
        view=_restore(frame)
        self.assertEqual(view.shape,(96,300,3))
        self.assertTrue((self.frame==frame).all())
        self.assertIsNone(_restore(frame*0))

    def test_agreement_is_preview_only(self):
        calls=[]
        def read(reader,pixels):
            calls.append(pixels.shape)
            return {"rec_text":"Rate: -82.34 kg","rec_score":.995}
        with patch("adaptive_ocr.panel.recognize",read):
            result=review_panel(None,self.frame,self.first)
        self.assertTrue(result.review_required)
        self.assertIn("check-paddle-views",result.warnings)
        self.assertIn("-82.34",result.text)
        self.assertEqual(self.first.raw,result.raw)
        self.assertEqual(result.lines,self.first.lines)
        self.assertEqual(len(calls),2)

    def test_missing_filter_and_oversized_input(self):
        with patch("adaptive_ocr.stroke_filter.restore",side_effect=FileNotFoundError):
            self.assertIsNone(review_panel(None,self.frame,self.first))
        self.assertIsNone(review_panel(None,SimpleNamespace(shape=(300,300,3)),self.first))

    def test_unsupported_line_model_falls_back(self):
        reader=SimpleNamespace(engine=object())
        self.assertIsNone(review_panel(reader,self.frame,self.first))
