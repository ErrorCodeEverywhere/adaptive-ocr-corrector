"""Faint text preparation stays optional, bounded and independent of OCR."""
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, OCRLine, OCRRouter, preprocess_image
from adaptive_ocr.adaptive import _desktop_input, _short_cores


@unittest.skipUnless(all(find_spec(m) for m in ("numpy","cv2","PIL")), "Image extras")
class FaintText(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame = np.full((36,160,3),255,np.uint8)
        tones = np.arange(128,176,dtype=np.uint8)
        for y in (6,18):
            self.frame[y:y+6,8:152:3] = tones[:,None]

    def test_geometry_and_unmodified_input(self):
        original = self.frame.copy()
        out = preprocess_image(self.frame,mode="windows")
        self.assertEqual(out.plan.reason,"windows-faint")
        self.assertEqual(out.image.shape,(208,704,3))
        self.assertEqual(out.plan.source_box((36,36,101,63)),(1,1,18,8))
        self.assertTrue((original==self.frame).all())
        self.assertTrue((out.image[:32]==255).all())
        self.assertFalse((out.image[32:-32,32:-32]==255).all())

    def test_same_reader_and_small_text_notice(self):
        calls = []
        class Reader:
            backend = "windows"
            def read_lines(self, pixels):
                calls.append(pixels.shape)
                return [OCRLine("Review this line",(40,50,480,76))]
        with OCRRouter({"windows": OCR(Reader())},strategy="adaptive") as router:
            result = router.read(self.frame,kind="text")
        self.assertEqual(calls,[(208,704,3)])
        self.assertEqual(result.raw,"Review this line")
        self.assertIn("check-small-text",result.warnings)
        self.assertTrue(result.review_required)

    def test_no_change_for_crisp_uniform_tall_or_colour_inputs(self):
        binary = self.frame.copy()
        binary[binary<177] = 150
        self.assertEqual(_desktop_input(binary,6)[1].reason,"windows-monochrome")
        core = self.frame.copy()
        core[:,8:26:3][core[:,8:26:3]<177] = 50
        self.assertEqual(_desktop_input(core,6)[1].reason,"windows-monochrome")
        self.assertEqual(_desktop_input(self.frame,8)[1].reason,"windows-monochrome")
        self.assertIsNone(_desktop_input(255-self.frame,6))
        colour = self.frame.copy()
        colour[:,:,2] = 0
        self.assertIsNone(_desktop_input(colour,6))
        self.assertIsNone(_desktop_input(self.frame.repeat(12,axis=1),6))

    def test_missing_weights_keep_previous_geometry(self):
        from adaptive_ocr.stroke_filter import restore
        def available(*args,profile):
            if profile=="faint":
                raise FileNotFoundError
            return restore(*args,profile=profile)
        with patch("adaptive_ocr.stroke_filter.restore",side_effect=available):
            pixels,plan = _desktop_input(self.frame,6)
        self.assertEqual(plan.reason,"windows-monochrome")
        self.assertEqual(pixels.shape,(208,864,3))
        with patch("adaptive_ocr.stroke_filter.restore",side_effect=FileNotFoundError):
            self.assertIsNone(_desktop_input(self.frame,6))

    def test_short_last_line_and_tall_single_line(self):
        import numpy as np
        self.assertTrue(_short_cores(np.array([0,100,120,110,100,1,2,1,10,9,10,8,0])))
        self.assertFalse(_short_cores(np.array([100]*12+[0,0]+[9]*4)))
        self.assertFalse(_short_cores(np.array([100]*6+[0,0]+[2]*4)))
