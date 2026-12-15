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
