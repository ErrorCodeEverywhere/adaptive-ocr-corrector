"""Page order, bounded fallback and source geometry at the public interface."""
from pathlib import Path
import contextlib, io, sys, tempfile, json, unittest
from importlib.util import find_spec
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/ocr-context-corrector/scripts'))
from adaptive_ocr import OCRRouter, ImageResult, MixedPage, image_cli


class Reader:
    def __init__(self,*outputs):
        self.outputs=iter(outputs)
        self.calls=[]
    def read(self,frame,*,mode):
        self.calls.append((frame.shape,mode))
        out=next(self.outputs)
        if isinstance(out,Exception):
            raise out
        return ImageResult(out,out,None,(),None,False)


class PageConfigTests(unittest.TestCase):
    def test_invalid_inputs_never_open_a_file(self):
        reader=Reader()
        with OCRRouter({"glm-ocr":reader}) as r:
            for limit in (True,None,0,65,1.5):
                self.assertRaises(ValueError,r.read_page,"none.png",max_regions=limit)
            self.assertRaises(ValueError,r.read_page,"none.png",protected_boxes=[(0,0,2,2)])
        self.assertRaises(RuntimeError,r.read_page,"none.png")
        self.assertFalse(reader.calls)

    def test_incompatible_cli_modes_fail_before_ocr(self):
        for opts in (["--max-regions","2"],["--page","--text"],["--page","--cells"],
                     ["--page","--value"],["--page","--kind","table"],
                     ["--page","--strategy","accurate"],["--page","--max-regions","0"]):
            with patch.object(sys,"argv",["image","--engine","auto",*opts]), \
                 contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
                image_cli.main()


@unittest.skipUnless(all(find_spec(x) for x in ("cv2","PIL","numpy")), "Optional image dependencies")
class PageTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np=np
        self.im=np.full((155,440,3),255,np.uint8)
        for y in (9,28):
            self.line(12,y,380)
        self.line(12,80,74)
        self.line(12,130,380)

    def line(self,x,y,w):
        for i in range(x,x+w,8):
            self.im[y:y+12,i:i+5]=0

    def test_one_page_multiple_readers(self):
        glm=Reader("First paragraph","Last paragraph")
        qwen=Reader("-3.14 V","3.14 V","3.14 V")
        with OCRRouter({"glm-ocr":glm,"qwen3-vl":qwen}) as r:
            page=r.read_page(self.im)
        self.assertIsInstance(page,MixedPage)
        self.assertEqual(page.size,(440,155))
        self.assertEqual(page.text,"First paragraph\n\n-3.14 V\n\nLast paragraph")
        self.assertEqual(page.raw,page.text)
        self.assertTrue(page.review_required)
        self.assertIn("sign",page.regions[1].result.warnings)
        self.assertEqual([x.result.primary for x in page.regions],["glm-ocr","qwen3-vl","glm-ocr"])
        for region in page.regions:
            x,y,r,b=region.box
            self.assertTrue(0<=x<r<=440 and 0<=y<b<=155)
        for a,b in zip(page.regions,page.regions[1:]):
            self.assertLessEqual(a.box[3],b.box[1])
        self.assertEqual(len(glm.calls),2)
        self.assertEqual(len(qwen.calls),3)

    def test_region_cap_uses_entire_input(self):
        reader=Reader("complete")
        with OCRRouter({"glm-ocr":reader}) as r:
            out=r.read_page(self.im,max_regions=2)
        self.assertEqual(out.text,"complete")
        self.assertIn("region-budget",out.warnings)
        self.assertEqual(out.regions[0].box,(0,0,440,155))
        self.assertEqual(len(reader.calls),1)

    def test_empty_page_does_not_invoke_reader(self):
        reader=Reader()
        with OCRRouter({"glm-ocr":reader}) as r:
            out=r.read_page(self.np.full_like(self.im,255))
        self.assertEqual(out.regions,())
        self.assertTrue(out.review_required)
        self.assertFalse(reader.calls)

    def test_one_crop_preserves_canvas(self):
        self.im[:]=255
        self.line(8,50,360)
        with OCRRouter({"glm-ocr":Reader("single")}) as r:
            page=r.read_page(self.im)
        self.assertEqual(page.regions[0].box,(0,0,440,155))
        self.assertIn("single-region",page.warnings)

    def test_left_column_before_right_column(self):
        self.im[:]=255
        for x in (12,250):
            for y in (10,28,46,99,117):
                self.line(x,y,164)
        with OCRRouter({"glm-ocr":Reader("A","B","C","D")}) as r:
            page=r.read_page(self.im)
        self.assertEqual(page.text,"A\n\nB\n\nC\n\nD")
        self.assertEqual(len(page.regions),4)
        self.assertLess(page.regions[1].box[0],page.regions[2].box[0])
        self.assertGreater(page.regions[1].box[1],page.regions[2].box[1])

    def test_ruled_table_stays_together(self):
        self.im[:]=255
        self.line(12,8,300)
        for x in [10,145,310]:
            self.im[64:145,x]=0
        for y in [64,104,144]:
            self.im[y,10:311]=0
        for y in (73,117):
            for x in (27,168):
                self.line(x,y,75)
        reader=Reader("Heading","A B C D","A","B","C","D")
        with OCRRouter({"glm-ocr":reader}) as r:
            page=r.read_page(self.im)
        self.assertEqual(len(page.regions),2)
        self.assertEqual(page.regions[1].result.reason,"table:column-geometry")

    def test_failed_region_does_not_consume_its_neighbors(self):
        with OCRRouter({"glm-ocr":Reader("top",RuntimeError("failed"),"bottom")}) as r:
            page=r.read_page(self.im)
        self.assertEqual(page.text,"top\n\nbottom")
        self.assertIn("region-failed",page.warnings)
        self.assertIsNone(page.regions[1].result)
        self.assertEqual(page.regions[1].error,"RuntimeError")

    def test_all_failed_is_not_an_empty_success(self):
        reader=Reader(*[OSError("failed") for _ in range(3)])
        with OCRRouter({"glm-ocr":reader}) as r:
            self.assertRaises(RuntimeError,r.read_page,self.im)

    def test_cli_json(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'mixed.png'
            Image.fromarray(self.im).save(path)
            args=["image",str(path),"--engine","auto","--page","--max-regions","2","--server","local","--model-dir","local"]
            buf=io.TextIOWrapper(io.BytesIO(),encoding='utf8')
            router=OCRRouter({"glm-ocr":Reader("all")})
            with patch.object(sys,'argv',args),patch.object(OCRRouter,'from_local',return_value=router), \
                 contextlib.redirect_stdout(buf):
                image_cli.main()
            page=json.loads(buf.buffer.getvalue())
            self.assertEqual(page["text"],"all")
            self.assertEqual(page["regions"][0]["box"],[0,0,440,155])

    def test_smart_stacked_preserves_one_whole_reading(self):
        reader=Reader("full page")
        with OCRRouter({"glm-ocr":reader}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"whole")
        self.assertEqual(result.text,"full page")
        self.assertEqual(result.regions[0].box,(0,0,440,155))
        self.assertEqual(len(reader.calls),1)

    def test_smart_columns_do_not_spend_a_whole_pass(self):
        self.im[:]=255
        for x in (12,250):
            for y in (10,28,46,99,117):
                self.line(x,y,164)
        reader=Reader("A","B","C","D")
        with OCRRouter({"glm-ocr":reader}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"split-columns")
        self.assertEqual(result.text,"A\n\nB\n\nC\n\nD")
        self.assertIsNone(result.first_pass)
        self.assertEqual(len(reader.calls),4)

    def test_empty_whole_reading_falls_back_to_regions(self):
        reader=Reader("","top","middle","end")
        with OCRRouter({"glm-ocr":reader}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"split-fallback")
        self.assertEqual(result.first_pass.raw,"")
        self.assertIn("whole-incomplete",result.warnings)
        self.assertEqual(result.text,"top\n\nmiddle\n\nend")
        self.assertTrue(result.review_required)

    def test_failed_whole_pass_still_reports_failure(self):
        reader=Reader(OSError("whole"),"top","middle","end")
        with OCRRouter({"glm-ocr":reader}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"split-fallback")
        self.assertIn("whole-failed",result.warnings)
        self.assertIsNone(result.first_pass)
        self.assertTrue(result.review_required)

    def test_partial_reading_survives_failed_recovery(self):
        class Unreliable:
            first=True
            def read(self,frame,*,mode):
                if not self.first:
                    raise OSError("offline")
                self.first=False
                return ImageResult("partial","partial",None,(),None,True,("output-truncated",))
        with OCRRouter({"glm-ocr":Unreliable()}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"failed-regions")
        self.assertEqual(result.text,"partial")
        self.assertIn("region-failed",result.warnings)
        self.assertTrue(all(r.error for r in result.regions))

    def test_smart_no_retries_for_legitimate_repetition_warning(self):
        class Repetition:
            def read(self,frame,*,mode):
                return ImageResult("yes yes yes","yes yes yes",None,(),None,True,("repeated-output",))
        with OCRRouter({"glm-ocr":Repetition()}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"whole")
        self.assertTrue(result.review_required)
        self.assertIn("repeated-output",result.regions[0].result.warnings)

    def test_smart_respects_limits_and_protection(self):
        reader=Reader("whole")
        with OCRRouter({"glm-ocr":reader}) as router:
            for bad in (0,None,1,"smart"):
                self.assertRaises(ValueError,router.read_page,self.im,smart=bad)
            self.assertRaises(ValueError,router.read_page,self.im,smart=True,protected_boxes=[(1,2,3,4)])
            result=router.read_page(self.im,smart=True,max_regions=1)
        self.assertEqual(result.decision,"region-budget")
        self.assertEqual(len(reader.calls),1)
        self.assertTrue(result.review_required)

    def test_blank_smart_page(self):
        with OCRRouter({"glm-ocr":Reader()}) as router:
            result=router.read_page(self.np.full_like(self.im,255),smart=True)
        self.assertEqual(result.decision,"empty")
        self.assertFalse(result.regions)

    def test_smart_cli_json(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'smart.png'
            Image.fromarray(self.im).save(path)
            args=["image",str(path),"--engine","auto","--page","--smart","--server","local","--model-dir","local"]
            buf=io.TextIOWrapper(io.BytesIO(),encoding='utf8')
            router=OCRRouter({"glm-ocr":Reader("whole")})
            with patch.object(sys,'argv',args),patch.object(OCRRouter,'from_local',return_value=router), \
                 contextlib.redirect_stdout(buf):
                image_cli.main()
            result=json.loads(buf.buffer.getvalue())
            self.assertEqual(result["decision"],"whole")
            self.assertEqual(result["regions"][0]["box"],[0,0,440,155])

    def test_dense_parallel_columns_only_in_selective_mode(self):
        self.im=self.np.full((180,650,3),255,self.np.uint8)
        for x in (10,335):
            for y in (10,30,50,70,110,130,150):
                self.line(x,y,296)
        with OCRRouter({"glm-ocr":Reader("left one","left two","right one","right two")}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"split-narrow")
        self.assertGreater(result.regions[2].box[0],result.regions[1].box[0])
        self.assertEqual(result.text,"left one\n\nleft two\n\nright one\n\nright two")

    def test_windows_tiny_aligned_spaces_are_not_nested_columns(self):
        self.im = self.np.full((72, 420, 3), 255, self.np.uint8)
        for x in (10, 220):
            for y in (13, 26):
                for start, stop in ((0, 60), (66, 180)):
                    for dx in range(start, stop, 4):
                        self.im[y:y+8, x+dx:x+dx+3] = 0
            self.im[51:58, x:x+40:2] = 0
        words = ("First paragraph here", "Caption one", "Second paragraph here", "Caption two")
        with patch("adaptive_ocr.mixed_page._letter_height", return_value=5), \
                OCRRouter({"windows":Reader(*words, "extra", "extra")}) as router:
            page = router.read_page(self.im, smart=True)
        self.assertEqual(len(page.regions), 4)
        self.assertEqual(page.text, "\n\n".join(words))
        self.assertGreater(page.regions[2].box[0], page.regions[1].box[2])

    def test_windows_caption_retry_is_only_a_preview(self):
        from adaptive_ocr import OCR
        from adaptive_ocr.layout import OCRLine

        frame = self.np.full((14, 54, 3), 255, self.np.uint8)
        for x in range(3, 48, 5):
            frame[3:10, x:x+3] = [[90, 135, 180], [50, 50, 50], [180, 135, 90]]

        class Blank:
            backend = "windows"

            def read_lines(self, image):
                if image.shape[0] == 4*14+64:
                    return [OCRLine(answer, (32, 32, 128, 64))]
                return []

        def split(*args, signals, **kwargs):
            signals.add("parallel-columns")
            return [((0, 0, 54, 14), ""), ((54, 0, 108, 14), "\n\n")], ()

        for answer in ("Chart Q", "42 ms", "x", "-4.2", "ID7"):
            with self.subTest(answer=answer), patch("adaptive_ocr.mixed_page._parts", split), \
                    OCRRouter({"windows":OCR(Blank())}) as router:
                page = router.read_page(self.np.hstack((frame, frame)), smart=True)
                self.assertFalse(page.raw.strip())
                self.assertTrue(page.review_required)
                self.assertFalse(page.regions[0].result.text)
                if answer == "Chart Q":
                    self.assertIn("windows-label-preview", page.warnings)
                    self.assertEqual(page.text, "Chart Q\n\nChart Q")
                else:
                    self.assertFalse(page.text.strip())

    def test_short_row_is_not_two_columns(self):
        self.im[:]=255
        self.line(15,9,180)
        self.line(221,9,185)
        self.line(15,48,393)
        with OCRRouter({"glm-ocr":Reader("whole")}) as router:
            result=router.read_page(self.im,smart=True)
        self.assertEqual(result.decision,"whole")
        self.assertEqual(result.text,"whole")
