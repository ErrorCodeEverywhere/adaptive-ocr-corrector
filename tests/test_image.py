"""The selector is independent of model files. Adapter tests use in-memory fakes."""
import sys
import tempfile
import unittest
from pathlib import Path
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, plan_image


def lines(h):
    return (b"\xff"*120+b"\x00"*120*h+b"\xff"*240)*3


class PlanTests(unittest.TestCase):
    def test_threshold(self):
        for h in (7,8,9,10,12,16):
            plan=plan_image(lines(h),120,3*(h+3))
            self.assertEqual(plan.ink_height,h)
            self.assertEqual(plan.scale,2 if h<=9 else 1)
            self.assertEqual(plan.padding,32 if h<=12 else 0)

    def test_padding_only(self):
        for size in (11,12,14,16):
            plan=plan_image(lines(size),120,3*(size+3))
            if size==16:
                # At this width the crop is narrower than 8 characters.
                self.assertEqual(plan.selected,"review")
            else:
                self.assertEqual((plan.selected,plan.scale,plan.padding),("pad_review",1,32))

    def test_full_size_margin_guard(self):
        for gap in (1,2,3,8):
            img=(b"\xff"*200*gap+b"\0"*200*16+b"\xff"*200*gap)*3
            plan=plan_image(img,200,(gap*2+16)*3)
            self.assertEqual(plan.selected,"pad_review" if gap<=2 else "review")
            self.assertEqual(plan.edge_space,gap)

    def test_consistent_center_gutter(self):
        row=b"\0"*116+b"\xff"*8+b"\0"*116
        img=(b"\xff"*240+row*8+b"\xff"*480)*6
        plan=plan_image(img,240,66)
        self.assertTrue(plan.center_gutter)
        self.assertEqual(plan.selected,"pad_review")
        self.assertEqual(plan.source_box((32,32,42,43)),(0,0,10,11))
        # A spanning line closes the gap.
        self.assertFalse(plan_image(img[:240]+b"\0"*240+img[480:],240,66).center_gutter)

    def test_medium_text_with_room_is_unchanged(self):
        for size in (10,12,13,14,16):
            image=(b"\xff"*600+b"\0"*(size*200)+b"\xff"*600)*4
            plan=plan_image(image,200,(size+6)*4)
            self.assertEqual(plan.selected,"review")
            self.assertEqual(plan.edge_space,3)

    def test_explicit_pad(self):
        for mode in ("pad","pad_review"):
            obj=plan_image(lines(7),120,30,mode=mode)
            self.assertEqual((obj.scale,obj.padding,obj.selected),(1,32,mode))

    def test_uncertain(self):
        plan=plan_image(bytes([255])*600,100,6)
        self.assertEqual(plan.reason,"no-clear-lines")
        self.assertEqual(plan.scale,1)
        self.assertEqual(plan_image(bytes(600),100,6).scale,1)

    def test_override(self):
        for mode in ("direct","review","enlarge","enlarge_review"):
            plan=plan_image(lines(7),120,30,mode=mode)
            self.assertEqual(plan.selected,mode)

    def test_inverse_coordinates(self):
        plan=plan_image(lines(7),120,30)
        self.assertEqual(plan.source_box((33,35,44,53)),(0,1,6,11))
        self.assertEqual(plan.source_box((0,0,300,122)),(0,0,120,30))
        self.assertEqual(plan.source_box((1,1,4,4)),(0,0,0,0))

    def test_reject_bad_options(self):
        for args in [(b"",1,0),(b"",3,4),(b"",5000,5000)]:
            with self.assertRaises(ValueError):
                plan_image(*args)
        with self.assertRaises(ValueError):
            plan_image(lines(7),120,30,mode="other")
        with self.assertRaises(ValueError):
            OCR("paddle")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                OCR.from_local(tmp,tmp)

    def test_large_frame_skips_enlargement(self):
        gray=(bytes(2000*8)+b"\xff"*4000)*201
        self.assertEqual(plan_image(gray,2000,2010).reason,"padding-fallback")
        self.assertEqual(plan_image(gray,2000,2010).selected,"pad_review")
        with self.assertRaises(ValueError):
            plan_image(gray,2000,2010,mode="enlarge")


class Fake:
    def __init__(self):
        self.shapes=[]

    def predict(self,*,input):
        self.shapes.append(input.shape)
        return [dict(rec_boxes=[[2,1,35,8]],rec_texts=["word"],rec_scores=[.99])]


@unittest.skipUnless(all(find_spec(x) for x in ("cv2","PIL","numpy")), "Optional image dependencies")
class AdapterTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame=np.frombuffer(lines(7),dtype=np.uint8).reshape(30,120,1).repeat(3,axis=2)
        self.engine=Fake()
        self.model=OCR(self.engine)

    def test_single_pass(self):
        copy=self.frame.copy()
        r=self.model.read(self.frame)
        self.assertEqual(self.engine.shapes,[(124,304,3)])
        self.assertTrue((self.frame==copy).all())
        self.assertEqual(r.plan.selected,"enlarge_review")

    def test_reuse(self):
        for mode in ("direct","enlarge","review","enlarge_review"):
            r=self.model.read(self.frame,mode=mode)
            self.assertEqual(r.raw,"word")
            self.assertEqual(r.layout is None,mode in ("direct","enlarge"))
        self.assertEqual(len(self.engine.shapes),4)

    def test_path_and_alpha(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"图.png"
            Image.new("RGBA",(100,20),(0,0,0,0)).save(f)
            r=self.model.read(f)
            self.assertEqual(r.plan.reason,"no-clear-lines")
            self.assertEqual(r.plan.source_size,(100,20))

    def test_exact_pixels_and_optional_warning(self):
        import numpy as np
        class Inspect:
            def predict(reader,*,input):
                self.assertEqual(input.shape,(94,184,3))
                self.assertTrue((input[32:-32,32:-32]==self.frame).all())
                self.assertTrue(np.all(input[:32]==255))
                return [dict(rec_boxes=[[32,32,92,44]],rec_texts=["1o0"],rec_scores=[.99])]
        r=OCR(Inspect(),mode="pad").read(self.frame)
        self.assertEqual(r.text,"1o0")
        self.assertEqual(r.warnings,("check-numeric-lookalike",))
        self.assertTrue(r.review_required)
        self.assertIsNone(r.layout)

    def test_pad_protected_boxes(self):
        class Reader:
            def __init__(self):
                self.calls=0
            def predict(self,crop):
                self.calls+=1
                return [dict(rec_text="extra words",rec_score=.99)]
        lines=Reader()
        m=OCR(self.engine,recognizer=lines,mode="pad_review")
        r=m.read(self.frame,protected_boxes=[(0,0,120,30)])
        self.assertEqual(lines.calls,0)
        self.assertIsNone(r.layout.analysis)
        self.assertEqual(r.plan.source_box((0,0,10,10)),(0,0,0,0))

    def test_bad_inputs(self):
        for opts in (dict(kind="invalid"),dict(max_retries=True),
                     dict(protected_boxes=[(0,0,121,5)])):
            with self.assertRaises(ValueError):
                self.model.read(self.frame,**opts)
        with self.assertRaises(ValueError):
            self.model.read(self.frame[:,:,0])
        self.assertEqual(self.engine.shapes,[])

    def test_protection_transforms_with_image(self):
        class LineReader:
            def __init__(self):
                self.calls=0
            def predict(self,crop):
                self.calls+=1
                return [dict(rec_text="extra text",rec_score=.99)]
        reader=LineReader()
        model=OCR(self.engine,recognizer=reader)
        r=model.read(self.frame,protected_boxes=[(0,0,120,30)])
        self.assertEqual(reader.calls,0)
        self.assertIsNone(r.layout.analysis)
        model.read(self.frame)
        self.assertGreater(reader.calls,0)


if __name__=="__main__":
    unittest.main()
