"""Selective Paddle retries with no model downloads or filesystem state."""
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import ImageResult, OCRLine, paddle_lines
from adaptive_ocr.engines import _Worker
from adaptive_ocr.paddle_review import _supported_measurement, review_crop
from adaptive_ocr.paddle_retry import recognize, crop


class Agreement(unittest.TestCase):
    def test_independent_confirmation_required(self):
        src = "Force: -19.60 kN"
        alt = "Force: -49.60 kN"
        self.assertTrue(_supported_measurement(src, alt, alt))
        self.assertFalse(_supported_measurement(src, alt, src))
        self.assertFalse(_supported_measurement(src, alt, "Torque: -49.60 kN"))

    def test_no_sign_decimal_unit_or_multiple_digit_swap(self):
        for alt in ("Mass: 3.81 kg", "Mass: +3.81 kg", "Mass: -3,81 kg",
                    "Mass: -38.1 kg", "Mass: -3.81 mg", "Mass: -3.81 KG",
                    "Mass: -4.80 kg", "Mass: -3.810 kg", "Mass: -381 kg"):
            self.assertFalse(_supported_measurement("Mass: -3.81 kg",alt,alt))

    def test_hertz_preserves_prefix(self):
        for alt in ("Speed: 12 mHz", "Speed: 12 kHz", "Speed: 13 MHz"):
            self.assertFalse(_supported_measurement("Speed: 12 MHZ",alt,alt))
        self.assertTrue(_supported_measurement("Speed: 12 MHZ","Speed: 12 MHz","Speed: 12 MHz"))

    def test_worker_protocol_is_scoped(self):
        self.assertTrue(callable(paddle_lines))
        with self.assertRaises(ValueError):
            _Worker([], "windows").paddle_line(None)
        w = _Worker([], "paddle")
        with patch.object(w, "_request", return_value=[None]) as request:
            self.assertIsNone(w.paddle_line(None))
            request.assert_called_once_with(None, prefix=b"line:")
        with patch.object(w, "_request", return_value=[]):
            self.assertRaises(ValueError, w.paddle_line, None)


def observation(strings, scores):
    lines = tuple(OCRLine(s,(2,3+15*i,140,15+15*i),conf)
                  for i,(s,conf) in enumerate(zip(strings,scores)))
    text = "\n".join(strings)
    return ImageResult(text,text,None,lines,None,False,())


@unittest.skipUnless(find_spec("numpy") and find_spec("cv2"),"image extras")
class LineReview(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame = np.full((54,170,3),255,np.uint8)
        for i in [5,20,35]:
            self.frame[i:i+7,6:136:4] = 0

    def run_form(self, originals, scores, replies, reads):
        values = iter([observation(originals,scores),*reads])
        self.calls=[]
        def read(frame, *, mode):
            self.calls.append(mode)
            return next(values)
        answers = iter(replies)
        def predict(images):
            text = next(answers)
            if isinstance(text,Exception):
                raise text
            return [dict(rec_text=text,rec_score=.97)]
        engine=SimpleNamespace(paddlex_pipeline=SimpleNamespace(text_rec_model=predict))
        reader=SimpleNamespace(engine=engine, read=read)
        return review_crop(reader,self.frame,7,vision=False)

    def test_skip_rereads_when_clear(self):
        r = self.run_form(["Batch: HA-9844","Load: +8.70 kN"],[.99,.999],[],[])
        self.assertEqual(self.calls,["direct"])
        self.assertEqual(r.text,r.raw)

    def test_missing_separator_with_identical_value(self):
        r=self.run_form(["Batch: AA-147","Load +1.40 kN","Area: West"],[.99,.95,.99],
                        ["Load: +1.40 kN"],[])
        self.assertIn("Load: +1.40 kN",r.text)
        self.assertIn("Load +1.40 kN",r.raw)
        self.assertTrue(r.review_required)

    def test_only_replace_with_both_observed_values(self):
        for value in ["Load: -93.13 kN","Load: -33.13 kN"]:
            r=self.run_form(["Batch: ZA-131","Load: -23.13 kN"],[.99,.93],
                            ["Load: -93.13 kN"],[observation(["Batch: ZA-131",value],[1.,1.])])
            self.assertEqual(r.text!=r.raw,value=="Load: -93.13 kN")
            self.assertEqual(self.calls,["direct","enlarge"])
            self.assertTrue(r.review_required)

    def test_failed_line_never_discards_source(self):
        r=self.run_form(["Batch: XO-101","Load: -3.10 N"],[.99,.93],[RuntimeError()],[])
        self.assertEqual(r.text,r.raw)
        self.assertIn("paddle-retry-failed",r.warnings)

    def test_reconstructed_id_cannot_change_measured_quantity(self):
        data=observation(["Batch: ZA-139","Load: -4.90 N"],[1.,1.])
        r=self.run_form(["Batch: ZA-133","Load: -3.10 N"],[.97,.99],[],[data,data])
        self.assertEqual(r.text,"Batch: ZA-139\nLoad: -3.10 N")
        self.assertIn("ZA-133",r.raw)
        self.assertTrue(r.review_required)

    def test_two_restorations_cannot_break_a_known_key(self):
        alt=observation(["Assat code: EX-307","Current: +2.25 mA"],[.99,.99])
        r=self.run_form(["Asset code: EX-307","Current: +2.25 mA"],[.97,.99],[],[alt,alt])
        self.assertEqual(r.raw,r.text)
        self.assertTrue(r.review_required)

    def test_no_sign_change_on_one_read(self):
        r=self.run_form(["Code: FN-987","Load: 1.25 N"],[.99,.92],
                        ["Load: -1.25 N","Load: 1.25 N"],[])
        self.assertEqual(r.text,r.raw)
        self.assertIn("check-paddle-views",r.warnings)

    def test_digit_check_preserves_all_other_fields(self):
        src=observation(["Code: FX-803","Tempo: 31.55 Hz","Note: Pump"],[1.,1.,1.])
        alt=observation(["Code: FX-003","Tempo: 34.55 Hz","Note: Dump"],[1.,1.,1.])
        for last in (src, alt):
            seq=iter([src,alt,last])
            reader=SimpleNamespace(read=lambda frame,mode:next(seq))
            r=review_crop(reader,self.frame,5,vision=True)
            self.assertTrue(r.review_required)
            self.assertEqual(r.raw,src.raw)
            self.assertEqual(r.text,src.raw if last is src else alt.raw.replace("Dump","Pump"))

    def test_frequency_uses_two_complete_views(self):
        alt=observation(["Code: FX-803","Rate: 1.25 kHz"],[.99,.99])
        r=self.run_form(["Code: FX-803","Rate: 1.25 kHZ"],[.99,.99],[],[alt,alt])
        self.assertEqual(r.text,alt.raw)
        self.assertIn("kHZ",r.raw)
        self.assertEqual(self.calls,["direct","direct","enlarge"])

    def test_bad_metadata_and_outside_box(self):
        self.assertIsNone(crop(self.frame,(-1,1,60,14),tight=False))
        self.assertIsNone(recognize(SimpleNamespace(engine=object()),self.frame))
        for s,score in [("a\nb",1.),("",1.),("line",float("nan")),("line",1.5)]:
            reader=SimpleNamespace(engine=object(),recognizer=SimpleNamespace(
                predict=lambda x:[dict(rec_text=s,rec_score=score)]))
            self.assertIsNone(recognize(reader,self.frame))

    def test_approximation_must_not_be_converted_without_agreement(self):
        first=observation(["Sensor: HB-993","Load: ~1.25 N"],[1.,1.])
        for confirm in ("Load: -1.25 N","Load: 1.25 N","Other: -1.25 N"):
            views=iter([first,observation(["Load: -1.25 N"],[1.]),observation([confirm],[1.])])
            reader=SimpleNamespace(read=lambda img,mode:next(views))
            with patch("adaptive_ocr.layout.ink_bands",return_value=[(2,4,40,11),(4,19,106,27)]):
                r=review_crop(reader,self.frame,6,vision=True)
            self.assertEqual(r.text!=r.raw,confirm=="Load: -1.25 N")
            self.assertTrue(r.review_required)
