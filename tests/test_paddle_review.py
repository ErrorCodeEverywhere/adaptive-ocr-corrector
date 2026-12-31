"""Fixed-reader regressions. The inputs contain no benchmark labels or font hints."""
from pathlib import Path
from importlib.util import find_spec
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, OCRLine, OCRRouter
from adaptive_ocr.paddle_review import reconcile, ordered_grid, _space_label, _joined
from types import SimpleNamespace


class FieldTests(unittest.TestCase):
    def test_spacing_only_changes_a_compound_key(self):
        self.assertEqual(_space_label("Batchnumber: MM-911"), "Batch number: MM-911")
        for s in ("Password: 7925", "Product: Batchnumber", "Batchnumber: Draft",
                  "Batch number: 18", "Parts: Productcode 199"):
            self.assertEqual(_space_label(s), s)

    def test_only_join_same_row_with_unchanged_contents(self):
        first=SimpleNamespace(raw="Force:\n-5.25 N",lines=(
            OCRLine("Force:", (2,5,32,14)), OCRLine("-5.25 N",(34,6,90,15))))
        self.assertTrue(_joined(first,"Force: -5.25 N"))
        self.assertFalse(_joined(first,"Force: 5.25 N"))
        first.lines=(first.lines[0], OCRLine("-5.25 N",(34,15,90,24)))
        self.assertFalse(_joined(first,"Force: -5.25 N"))

    def test_protect_valid_measurement_and_sign(self):
        for alt in ("Torque: 0.74 Nm", "Torque: -074 Nm", "Torque: -0.74 nm",
                    "Torque: -0.74", "Torque: -0,74 Nm"):
            self.assertEqual(reconcile("Torque: -0.74 Nm", [alt,alt]), "Torque: -0.74 Nm")

    def test_changes_require_observed_support(self):
        self.assertEqual(reconcile("Batch: QS-501",["Batch: QS-591"]), "Batch: QS-501")
        self.assertEqual(reconcile("Batch: QS-501",["Batch: QS-591"]*2), "Batch: QS-591")
        self.assertEqual(reconcile("Batch: QS-501",["Batch: QS-5O1"]*2), "Batch: QS-501")
        self.assertEqual(reconcile("Batch: QS-501",["Date: QS-591"]*2), "Batch: QS-501")
        self.assertEqual(reconcile("Lot: QS-501",["Lot: QS-5010"]*2), "Lot: QS-501")

    def test_never_copy_another_rows_value(self):
        self.assertEqual(reconcile("Tax: 8.6 mg", ["Max: 9.6 mg"]*2),"Tax: 8.6 mg")
        self.assertEqual(reconcile("Time: 11-20", ["Time: 11.20"]*2),"Time: 11-20")
        self.assertEqual(reconcile("Net: 1.5mV", ["Net: 1.5 mV"]), "Net: 1.5 mV")

    def test_ambiguous_column_stays_unformatted(self):
        lines=[OCRLine(s,(i*90,j*20,i*90+40,j*20+17)) for j,row in
               enumerate([["Team","Low","High"],["A","2","3"],["B","4","5"],["C","6","7"]])
               for i,s in enumerate(row)]
        self.assertEqual(ordered_grid(lines), "Team\tLow\tHigh\nA\t2\t3\nB\t4\t5\nC\t6\t7")
        del lines[7]
        self.assertIn("B\t\t5",ordered_grid(lines))
        lines.insert(5,OCRLine("1",(94,21,134,37)))
        self.assertIsNone(ordered_grid(lines))


@unittest.skipUnless(find_spec("cv2") and find_spec("numpy"),"needs images")
class RoutingTests(unittest.TestCase):
    def test_vision_disagreement_requires_plain_confirmation(self):
        import numpy as np
        from adaptive_ocr import ImageResult
        from adaptive_ocr.paddle_review import review_crop
        original="Batch: MR-303\nRate: 3.12 V"
        changed=original.replace("MR-303","NR-303")
        for last in (original, changed):
            values=iter([original,changed,changed,last])
            def read(image,mode):
                v=next(values)
                return ImageResult(v,v,None,(),None,False,())
            r=review_crop(SimpleNamespace(read=read),np.zeros((40,140,3),dtype='uint8'),7,vision=True)
            self.assertEqual((r.raw,r.text),(original,last))
            self.assertTrue(r.review_required)

    def test_normal_vision_text_keeps_first_and_no_extra_calls(self):
        import numpy as np
        from adaptive_ocr import ImageResult
        from adaptive_ocr.paddle_review import review_crop
        original="Item: MR-303\nRate: 3.12 V"
        seq=iter([ImageResult(original,original,None,(),None,True,("prior",))])
        r=review_crop(SimpleNamespace(read=lambda image,mode:next(seq)),
                      np.zeros((110,240,3),dtype='uint8'),12,vision=True)
        self.assertEqual(r.warnings,("prior",))

    def test_no_height_still_allows_a_grid(self):
        import numpy as np
        from adaptive_ocr import ImageResult
        from adaptive_ocr.paddle_review import review_crop
        lines=tuple(OCRLine(s,(i*85,j*19,i*85+35,j*19+16)) for j,row in
                    enumerate([["A","B","C"],["one","-3","6"],["two","0","4"]])
                    for i,s in enumerate(row))
        raw="\n".join(c.text for c in lines)
        first=ImageResult(raw,raw,None,lines,None,False,())
        r=review_crop(SimpleNamespace(read=lambda image,mode:first),
                      np.zeros((80,230,3),dtype='uint8'),None,vision=False)
        self.assertEqual(r.text,"A\tB\tC\none\t-3\t6\ntwo\t0\t4")
        self.assertEqual(r.raw,raw)

    def run_reader(self,outputs):
        import numpy as np
        class Engine:
            backend="paddle"
            def read_lines(self,frame):
                text=next(outputs)
                if isinstance(text,Exception):
                    raise text
                return tuple(OCRLine(s,(2,4+12*i,137,12+12*i))
                             for i,s in enumerate(text.splitlines()))
        pixels=np.full((64,180,3),255,dtype=np.uint8)
        for y in [4,16,28]:
            pixels[y:y+7,6:152:3]=0
        with OCRRouter({"paddle":OCR(Engine())},strategy="adaptive") as router:
            return router.read_page(pixels,smart=True)

    def test_conflict_is_visible_without_overwriting_source(self):
        base="Device: XB-301\nForce: -12.25 kN\nLine: 3"
        bad=base.replace("-12.25 kN","12.25 KN")
        page=self.run_reader(iter([base,bad,bad]))
        self.assertEqual(page.text,base)
        self.assertEqual(page.raw,base)
        self.assertTrue(page.review_required)
        self.assertIn("check-paddle-views",page.warnings)

    def test_retry_failure_keeps_original(self):
        base="Device: XB-301\nForce: -12.25 kN\nLine: 3"
        page=self.run_reader(iter([base,RuntimeError('unavailable')]))
        self.assertEqual(page.raw,base)
        self.assertEqual(page.text,base)
        self.assertIn("paddle-retry-failed",page.warnings)
