"""Public routing boundaries. No trained models, cache or labels required."""
import contextlib
from dataclasses import asdict
from importlib.util import find_spec
from io import BytesIO, TextIOWrapper, StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/ocr-context-corrector/scripts'))
from adaptive_ocr import OCRRouter, ImageResult, TableResult, ValueCheck, image_cli


class Reader:
    def __init__(self,*replies):
        self.replies = iter(replies)
        self.calls = []

    def read(self,frame,*,mode):
        self.calls.append(mode)
        text = next(self.replies)
        if isinstance(text,Exception):
            raise text
        return ImageResult(text,text,None,(),None,not text,("empty-output",) if not text else ())


class ConfigurationTests(unittest.TestCase):
    def test_explicit_selection_does_not_change_default(self):
        with OCRRouter({"paddle":Reader()}) as router:
            self.assertEqual(router.strategy,"balanced")
        with OCRRouter({"paddle":Reader()},strategy="adaptive") as router:
            self.assertEqual(router.strategy,"adaptive")
            self.assertRaises(ValueError,router.read,"no.png",protected_boxes=[(0,0,4,4)])
        self.assertRaises(RuntimeError,router.read,"no.png")

    def test_numeric_override_requires_adaptive(self):
        argv=["adaptive-ocr-image",__file__,"--kind","value","--engine","auto"]
        with patch.object(sys,"argv",argv),contextlib.redirect_stderr(StringIO()):
            self.assertRaises(SystemExit,image_cli.main)


@unittest.skipUnless(all(find_spec(lib) for lib in ("cv2","PIL","numpy")), "Optional image dependencies")
class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.field=np.full((44,265,3),255,np.uint8)
        self.field[9:24,60:147:3]=0
        self.prose=np.full((80,420,3),255,np.uint8)
        for y in (8,31,54):
            self.prose[y:y+13,8:376:4]=0
        self.cells=np.full((60,240,3),255,np.uint8)
        self.cells[:,[0,79,159,239]]=0
        self.cells[[0,59],:]=0
        for x in (10,94,176):
            self.cells[9:17,x:x+20]=0
        self.cells[34:42,10:31]=0

    def test_prose_and_compact_values_use_different_readers(self):
        a=Reader("Read the instructions.")
        b=Reader("3.14 mW","3.14 MW","3.14 MW")
        with OCRRouter({"glm-ocr":a,"qwen3-vl":b},strategy="adaptive") as router:
            r=router.read(self.prose)
            self.assertEqual((r.primary,r.text),("glm-ocr","Read the instructions."))
            self.assertFalse(b.calls)
            r=router.read(self.field)
        self.assertEqual(r.primary,"qwen3-vl")
        self.assertEqual(b.calls,["enlarge","direct","direct"])
        self.assertEqual(r.text,"3.14 mW")
        self.assertIn("unit-case",r.warnings)
        self.assertTrue(r.review_required)
        self.assertIsInstance(r.readings[r.primary],ValueCheck)
        self.assertEqual(r.readings[r.primary].alternative,"3.14 MW")

    def test_compact_identifier_is_not_a_quantity(self):
        reader=Reader("sqlite3_column_int")
        with OCRRouter({"qwen3-vl":reader}) as router:
            r=router.read(self.field,strategy="adaptive")
        self.assertEqual(r.reason,"text:compact-label")
        self.assertEqual(reader.calls,["enlarge"])

    def test_grid_recovers_missing_cells(self):
        a=Reader("A B","A B","C","D","C","D")
        with OCRRouter({"glm-ocr":a,"qwen3-vl":Reader()},strategy="adaptive") as router:
            r=router.read(self.cells)
        self.assertEqual(r.primary,"glm-ocr")
        self.assertEqual((r.raw,r.text),("A B","A B\tC\tD"))
        self.assertIsInstance(r.readings["glm-ocr"],TableResult)
        self.assertEqual(r.readings["glm-ocr"].retries,5)
        self.assertTrue(r.review_required)

    def test_empty_table_can_still_be_recovered(self):
        reader=Reader("","A B","C","D","A B","C","D")
        with OCRRouter({"windows":reader},strategy="adaptive") as router:
            r=router.read(self.cells)
        self.assertEqual(r.text,"A B\tC\tD")
        self.assertEqual(r.raw,"")
        self.assertTrue(r.review_required)

    def test_low_resource_reader(self):
        reader=Reader("2.3","2.3","2.3")
        with OCRRouter({"paddle":reader},strategy="adaptive") as router:
            r=router.read(self.field)
        self.assertEqual((r.primary,r.calls),("paddle",("paddle",)))
        self.assertEqual(r.readings["paddle"].status,"consistent")

    def test_windows_tiny_text_keeps_source_coordinates(self):
        from adaptive_ocr import OCR
        from adaptive_ocr.layout import OCRLine
        import numpy as np

        class Lines:
            def read_lines(self, image):
                frames.append(image.shape[:2])
                return [OCRLine("Read this short line", (35, 38, 62, 47))]

        for backend, height, scale in (("windows", 8, 3), ("windows", 9, 2),
                                       ("tesseract-js", 8, 2)):
            with self.subTest(backend=backend, height=height):
                frames = []
                frame = np.full((50, 360, 3), 255, np.uint8)
                for y in (6, 20, 34):
                    frame[y:y+height, 6:350:3] = 0
                reader = OCR(Lines())
                reader.engine.backend = backend
                with OCRRouter({backend:reader}, strategy="adaptive") as router:
                    result = router.read(frame)
                self.assertEqual(frames, [(50*scale+64, 360*scale+64)])
                reading = result.readings[backend]
                self.assertEqual(reading.plan.scale, scale)
                self.assertEqual(reading.plan.source_size, (360, 50))
                if scale == 3:
                    self.assertEqual(reading.plan.source_box(reading.lines[0].box), (1, 2, 10, 5))
                    self.assertEqual(reading.plan.reason, "windows-small-text")
                    self.assertIn("check-small-text", result.warnings)
                    self.assertTrue(result.review_required)
                    self.assertEqual(reader.read(frame, mode="enlarge").plan.scale, 2)
                    self.assertEqual(reader.read(frame, mode="direct").plan.scale, 1)
                    frame[:, ::2] = 255
                    with OCRRouter({"windows": reader}, strategy="adaptive") as router:
                        sparse = router.read(frame)
                    self.assertEqual(sparse.readings["windows"].plan.scale, 2)

    def test_windows_subpixel_text_preserves_geometry_and_channel_order(self):
        from adaptive_ocr import OCR
        from adaptive_ocr.layout import OCRLine
        import numpy as np

        frames = []

        class Lines:
            backend = "windows"

            def read_lines(self, image):
                frames.append(image)
                return [OCRLine("An example of small text", (35, 38, 62, 47))]

        # Synthetic RGB subpixels sample the same stroke at small offsets.
        image = np.full((52, 240, 3), 255, np.uint8)
        for y in (6, 21, 36):
            for x in range(10, 224, 6):
                image[y:y+8, x:x+3] = [[90, 135, 180], [50, 50, 50], [180, 135, 90]]
        with OCRRouter({"windows": OCR(Lines())}, strategy="adaptive") as router:
            for source in (image, image[:, :, ::-1]):
                result = router.read(source, kind="text")
                reading = result.readings["windows"]
                self.assertEqual(reading.plan.reason, "windows-restored")
                self.assertEqual(reading.plan.scale, 4)
                self.assertEqual(reading.plan.source_box(reading.lines[0].box), (0, 1, 8, 4))
                self.assertIn("check-small-text", result.warnings)
                self.assertTrue(result.review_required)
            self.assertEqual(len(frames), 2)
            self.assertEqual(frames[0].shape, (272, 1024, 3))
            np.testing.assert_array_equal(frames[0], frames[1])
            np.testing.assert_array_equal(frames[0][:,:,0], frames[0][:,:,2])
            taller = image.copy()
            for y in (6, 21, 36):
                taller[y+8] = image[y]
            self.assertEqual(router.read(taller, kind="text").readings["windows"].plan.scale, 3)
            single = router.read(taller[:20], kind="text")
            self.assertEqual(single.readings["windows"].plan.scale, 2)
            for plain in (taller[:,:,1:2].repeat(3, axis=2),
                          np.where(taller < 255, [120, 60, 10], 255).astype(np.uint8)):
                result = router.read(plain, kind="text")
                self.assertEqual(result.readings["windows"].plan.scale, 2)

    def test_recover_only_a_confirmed_missing_prefix(self):
        from adaptive_ocr import OCR
        from adaptive_ocr.layout import OCRLine
        import numpy as np
        image = np.full((24, 240, 3), 255, np.uint8)
        for x in range(10, 224, 6):
            image[7:14, x:x+3] = [[90, 135, 180], [50, 50, 50], [180, 135, 90]]
        body = "appears in the following expression."

        class Lines:
            backend = "windows"

            def read_lines(self, frame):
                if frame.shape[0] == 4*24+64:
                    return [OCRLine(body, (300, 60, 928, 88))]
                return [OCRLine(other, (62, 53, 704, 74))]

        for other in ("A missing term " + body, "Total 72 " + body, "An unrelated reading"):
            with OCRRouter({"windows":OCR(Lines())}, strategy="adaptive") as router:
                result = router.read(image, kind="text")
                self.assertEqual(result.raw, body)
                if other.startswith("A missing"):
                    self.assertIn("windows-prefix-preview", result.warnings)
                    self.assertEqual(result.text, other)
                else:
                    self.assertEqual(result.text, body)

    def test_grayscale_strokes_preserve_horizontal_box_scale(self):
        from adaptive_ocr import OCR
        from adaptive_ocr.layout import OCRLine
        import numpy as np
        frames = []

        class Lines:
            backend = "windows"

            def read_lines(self, frame):
                frames.append(frame.shape)
                return [OCRLine("A small text example", (37, 36, 103, 63))]

        image = np.full((38, 200, 3), 255, np.uint8)
        for y in (6, 18):
            image[y:y+6, 8:190:4] = 110
            image[y:y+6, 9:190:4] = 210
        with OCRRouter({"windows": OCR(Lines())}, strategy="adaptive") as r:
            result = r.read(image, kind="text")
            self.assertEqual(frames, [(216, 1064, 3)])
            plan = result.readings["windows"].plan
            self.assertEqual(plan.reason, "windows-monochrome")
            self.assertEqual(plan.source_box((37, 36, 103, 63)), (1, 1, 15, 8))
            self.assertIn("check-small-text", result.warnings)
            self.assertEqual(r.read(255-image, kind="text").readings["windows"].plan.scale, 3)

    def test_dense_rows_and_explicit_numeric_mode(self):
        import numpy as np
        from adaptive_ocr import OCR
        from adaptive_ocr.layout import OCRLine

        class Lines:
            backend = "windows"

            def read_lines(self, image):
                return [OCRLine("Separate lines in the crop", (32, 32, 100, 46))]

        # A faint vertical bridge joins two rows in the coarse ink profile.
        frame = np.full((44, 250, 3), 255, np.uint8)
        for y in (10, 18):
            for x in range(9, 238, 6):
                frame[y:y+6, x:x+3] = [[100, 137, 167], [142, 110, 142], [167, 137, 100]]
        frame[16:18, 10:12] = 165
        with OCRRouter({"windows": OCR(Lines())}, strategy="adaptive") as router:
            result = router.read(frame, kind="text")
            self.assertEqual(result.readings["windows"].plan.reason, "windows-desktop")
            self.assertTrue(result.review_required)
            value = router.read(frame, kind="value")
            self.assertIsInstance(value.readings["windows"], ValueCheck)
            self.assertEqual(value.reason, "value:explicit")

    def test_weak_columns_are_flagged(self):
        import numpy as np
        img=np.full((90,550,3),255,np.uint8)
        for x in [8,180,360]:
            img[10:24,x:x+95:3]=0
        for y in (32,55):
            img[y:y+14,8:110:3]=0
        with OCRRouter({"glm-ocr":Reader("uncertain row")},strategy="adaptive") as router:
            r=router.read(img)
        self.assertEqual(r.reason,"table:weak-columns")
        self.assertTrue(r.review_required)
        self.assertIn("table-no-grid",r.warnings)

    def test_fallback_and_failed_reader_remain_visible(self):
        a=Reader(RuntimeError("provider unavailable"))
        b=Reader("9.00","9.00","9.00")
        with OCRRouter({"qwen3-vl":a,"paddle":b},strategy="adaptive") as router:
            r=router.read(self.field)
        self.assertEqual(r.primary,"paddle")
        self.assertEqual(r.failures,{"qwen3-vl":"RuntimeError"})
        self.assertIn("fallback-used",r.warnings)
        self.assertTrue(r.review_required)

    def test_unusable_first_keeps_its_raw_text(self):
        a=Reader("")
        b=Reader("second")
        with OCRRouter({"glm-ocr":a,"paddle":b},strategy="adaptive") as router:
            r=router.read(self.prose)
        self.assertEqual((r.raw,r.text),("","second"))
        self.assertEqual(r.primary,"paddle")
        self.assertTrue(r.review_required)

    def test_explicit_hint_and_unknown_kind(self):
        reader=Reader("label")
        with OCRRouter({"glm-ocr":reader},strategy="adaptive") as router:
            self.assertRaises(ValueError,router.read,self.prose,kind="other")
            r=router.read(self.field,kind="text")
        self.assertEqual(r.reason,"text:explicit")
        self.assertEqual(reader.calls,["enlarge"])

    def test_lazy_factory_is_reused_and_closed(self):
        events=[]
        @contextlib.contextmanager
        def make():
            events.append("open")
            try:yield Reader("first","second")
            finally:events.append("close")
        with OCRRouter(factories={"glm-ocr":make},strategy="adaptive") as router:
            router.read(self.prose)
            router.read(self.prose)
        self.assertEqual(events,["open","close"])

    def test_cli_uses_same_path(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"case.png"
            Image.fromarray(self.field).save(path)
            args=["adaptive-ocr-image",str(path),"--engine","auto","--strategy","adaptive",
                  "--server","example","--model-dir","example","--profiles","glm-ocr","qwen3-vl"]
            output=TextIOWrapper(BytesIO(),encoding="utf8")
            router=OCRRouter({"qwen3-vl":Reader("4.56 V","4.56 V","4.56 V")},strategy="adaptive")
            with patch.object(sys,"argv",args),patch.object(OCRRouter,"from_local",return_value=router) as make, \
                    contextlib.redirect_stdout(output):
                image_cli.main()
            self.assertEqual(make.call_args.kwargs["strategy"],"adaptive")
            result=json.loads(output.buffer.getvalue())
            self.assertEqual(result["text"],"4.56 V")
            self.assertEqual(result["readings"]["qwen3-vl"]["status"],"consistent")
