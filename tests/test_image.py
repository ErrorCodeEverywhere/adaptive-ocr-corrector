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


class TableMatchingTests(unittest.TestCase):
    def test_unique_missing_cells_only(self):
        from adaptive_ocr.table import _omitted
        self.assertEqual(_omitted("left right", ["left","middle","right"]),(1,))
        self.assertEqual(_omitted("one", ["one","two","three"]),(1,2))
        self.assertIsNone(_omitted("twice", ["twice","twice"]))
        self.assertIsNone(_omitted("a 110", ["a","10","label"]))
        self.assertIsNone(_omitted("wrong field", ["right field","more"]))

    def test_wrapped_word_requires_complete_agreement(self):
        from adaptive_ocr.table import TableCell, _restore_wrap
        parts = ["first","start next","a value"]
        grid = [((0,i),None,None,n) for i,n in enumerate([1,2,1])]
        cells = [TableCell(0,i,(0,0,10,10),v,True) for i,v in enumerate(parts)]
        self.assertEqual(_restore_wrap("first start a value next",cells,grid),
                         "first start next a value")
        self.assertIsNone(_restore_wrap("first start a different value next",cells,grid))
        self.assertIsNone(_restore_wrap("first start a value next next",cells,grid))


@unittest.skipUnless(all(find_spec(x) for x in ("cv2","PIL","numpy")), "Optional image dependencies")
class TableImageTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame=np.full((60,240,3),255,np.uint8)
        self.frame[:,[0,79,159,239]]=0
        self.frame[[0,59],:]=0
        for start in [10,94,176]:
            self.frame[9:17,start:start+20]=0
        self.frame[34:42,10:31]=0

    def reader(self,*responses):
        from types import SimpleNamespace
        queue=iter(responses)
        self.calls=[]
        class Backend:
            def read_region(_,frame,plan):
                self.calls.append((frame.shape,plan.selected))
                response=next(queue)
                if isinstance(response,Exception):
                    raise response
                raw,status=response if isinstance(response,tuple) else (response,"stop")
                return SimpleNamespace(raw=raw,plan=plan,finish_reason=status,
                                       warnings=(),review_required=not raw)
        return OCR(Backend())

    def test_recovery_verifies_new_cells(self):
        reader=self.reader("A B","A\nB","C","D","C","D")
        result=reader.read_table(self.frame)
        self.assertEqual((result.raw,result.text),("A B","A B\tC\tD"))
        self.assertEqual((result.retries,result.decision),(5,"recovered"))
        self.assertEqual([c.verified for c in result.cells],[False,True,True])
        self.assertEqual(result.cells[1].box,(80,1,159,59))
        self.assertTrue(result.review_required)
        self.assertEqual(self.calls[-1][1],"direct")

    def test_matching_reading_keeps_format(self):
        text="A  B\nC D"
        result=self.reader(text,"A B","C","D").read_table(self.frame)
        self.assertEqual((result.raw,result.text,result.decision),(text,text,"unchanged"))

    def test_visual_line_order(self):
        result=self.reader("A C D B","A\nB","C","D").read_table(self.frame)
        self.assertEqual(result.text,"A B\tC\tD")
        self.assertIn(result.decision,("row-order","wrap-order"))

    def test_missing_middle_and_empty_slot(self):
        result=self.reader("A B D","A B","C","D","C").read_table(self.frame)
        self.assertEqual(result.text,"A B\tC\tD")
        self.frame[9:17,94:114]=255
        result=self.reader("A B","A B","D","D").read_table(self.frame)
        self.assertEqual(result.text,"A B\t\tD")
        self.assertFalse(result.cells[1].occupied)

    def test_uncertain_content_is_never_substituted(self):
        for attempts,decision in [
                (["A B","C","D","G"],"unconfirmed"),
                (["A B","", "D"],"inconclusive"),
                (["A B",("C","length")],"inconclusive"),
                (["A B",RuntimeError("backend offline")],"retry-failed"),
                (["A X","C","D"],"disagreement")]:
            r=self.reader("A B",*attempts).read_table(self.frame)
            self.assertEqual(r.text,r.raw)
            self.assertTrue(r.review_required)
            self.assertEqual(r.decision,decision)

    def test_retry_budget(self):
        for limit,calls in [(0,0),(2,0),(3,3),(4,3)]:
            r=self.reader("A B","A B","C","D").read_table(self.frame,max_retries=limit)
            self.assertEqual((r.text,r.retries),("A B",calls))

    def test_validation_before_ocr(self):
        reader=self.reader()
        for limit in (True,-1,65,1.1,None):
            self.assertRaises(ValueError,reader.read_table,self.frame,max_retries=limit)
        self.assertRaises(ValueError,reader.read_table,self.frame,protected_boxes=[(0,0,10,10)])
        self.assertEqual(self.calls,[])

    def test_skip_unstructured_and_truncated(self):
        r=self.reader("unstructured").read_table(self.frame[4:20,2:74])
        self.assertEqual(r.decision,"no-grid")
        r=self.reader(("cut","length")).read_table(self.frame)
        self.assertEqual((r.text,r.decision),("cut","incomplete-input"))

    def test_no_recovery_with_inferred_columns(self):
        import numpy as np
        im=np.full((44,380,3),255,np.uint8)
        for start in [8,150,300]:
            im[6:17,start:start+50]=0
        im[24:36,150:196]=0
        r=self.reader("A","A","B C","D").read_table(im)
        self.assertEqual((r.text,r.decision),("A","unruled-disagreement"))

    def test_multirow_order(self):
        import numpy as np
        frame=np.vstack([self.frame,self.frame])
        r=self.reader("A B C D E F","A B","C","D","E","F","G","G").read_table(frame)
        self.assertEqual(r.text,"A B\tC\tD\nE\tF\tG")


    def test_smart_does_not_change_full_default(self):
        responses = ("Left label filled column", "Left label", "filled", "column")
        default = self.reader(*responses).read_table(self.frame)
        manual = self.reader(*responses).read_table(self.frame, smart=False)
        self.assertEqual(default,manual)
        self.assertEqual(default.retries,3)

    def test_smart_skip_with_clear_coverage(self):
        import numpy as np
        im = self.frame.copy()
        for x in [10,94,176]:
            im[10:16,x+4:x+6]=255
        im[35:41,14:16]=255
        result = self.reader("Left label filled column").read_table(im, smart=True)
        self.assertEqual((result.decision, result.retries), ("coverage-skip", 0))
        self.assertEqual(result.raw, result.text)
        self.assertFalse(result.cells)

    def test_smart_missing_content_still_needs_confirmation(self):
        ok=self.reader("A B","A B","C","D","C","D").read_table(self.frame,smart=True)
        self.assertEqual((ok.decision,ok.retries),("recovered",5))
        bad=self.reader("A B","A B","C","D","C","X").read_table(self.frame,smart=True)
        self.assertEqual((bad.text,bad.decision),("A B","unconfirmed"))

    def test_smart_budget_lower_bound(self):
        import numpy as np
        frame=np.vstack([self.frame,self.frame])
        out=self.reader("E F","A B","D").read_table(frame, max_retries=7,smart=True)
        self.assertEqual((out.decision,out.retries,out.text),("budget",2,"E F"))
        self.assertTrue(out.review_required)

    def test_smart_prefix_probe(self):
        import numpy as np
        im=np.full((60,300,3),255,np.uint8)
        im[:,[0,65,299]]=0
        im[[0,59],:]=0
        im[10:23,8:38:2]=0
        im[10:23,83:243:3]=0
        im[34:47,83:203:3]=0
        text="Name This is a long description of a place\nthat continues here"
        out=self.reader(text,"Name").read_table(im, smart=True)
        self.assertEqual((out.retries,out.decision,out.text),(1,"prefix-skip",text))
        out=self.reader(text,"Town",text,"Town").read_table(im,smart=True)
        self.assertEqual((out.retries,out.decision),(3,"recovered"))
        self.assertTrue(out.text.startswith("Town\t"))

    def test_smart_repeated_label_requires_body(self):
        import numpy as np
        im=np.full((60,300,3),255,np.uint8)
        im[:,[0,65,299]]=0
        im[[0,59],:]=0
        im[10:23,8:38:2]=0
        im[10:23,82:112:2]=0
        im[10:23,124:243:3]=0
        im[34:47,83:203:3]=0
        text="Move this long description of a place and\ncontinue to the page below"
        out=self.reader(text,"Move",text,"Move").read_table(im,smart=True)
        self.assertEqual((out.retries,out.decision),(3,"recovered"))

    def test_smart_option_checks(self):
        from unittest.mock import patch
        from contextlib import redirect_stderr
        from io import StringIO
        from adaptive_ocr import image_cli
        reader=self.reader()
        for flag in (0, 1, None, "yes"):
            self.assertRaises(ValueError,reader.read_table,self.frame,smart=flag)
        self.assertEqual(self.calls,[])
        with patch.object(sys,"argv",["adaptive-ocr-image","--smart"]),redirect_stderr(StringIO()):
            self.assertRaises(SystemExit,image_cli.main)

    def test_table_cli(self):
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import TextIOWrapper,BytesIO
        import json
        from PIL import Image
        from adaptive_ocr import image_cli
        with tempfile.TemporaryDirectory() as tmp:
            png=Path(tmp)/"grid.png"
            Image.fromarray(self.frame).save(png)
            reader=self.reader("A B","A B","C","D","C","D")
            buffer=TextIOWrapper(BytesIO(),encoding="utf8")
            with patch.object(image_cli,"_reader",return_value=reader),redirect_stdout(buffer),patch.object(
                    sys,"argv",["adaptive-ocr-image",str(png),"--engine","glm-ocr","--cells"]):
                image_cli.main()
            self.assertEqual(json.loads(buffer.buffer.getvalue())["decision"],"recovered")


if __name__=="__main__":
    unittest.main()
