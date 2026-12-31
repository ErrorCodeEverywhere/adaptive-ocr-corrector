"""The optional view must preserve the user's reader, original pixels and boxes."""
from contextlib import nullcontext
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"installer"), str(ROOT/"skills/ocr-context-corrector/scripts")]
from adaptive_ocr import Pipeline, preprocess_image
from adaptive_ocr.pipeline import MODES


class Contract(unittest.TestCase):
    def test_opt_in_only(self):
        self.assertIn("small-text", MODES)
        self.assertEqual(Pipeline().preprocessing, "auto")
        self.assertFalse(Pipeline(preprocessing="small-text").learning)

    def test_hot_worker_restarts_on_mode_change(self):
        from wizard import Session
        with TemporaryDirectory() as root, patch("wizard.recommend", return_value="light"), patch("wizard.BatchJob") as job:
            s = Session(Path(root), discover=False)
            job.return_value.project = "first"
            job.return_value._read.return_value = {"text":"ok"}
            for enabled in (False, True, True, False):
                s.read_windows(b"frame", "first", enabled)
            self.assertEqual([c.args[1]["small_text"] for c in job.call_args_list], [False, True, False])
            self.assertEqual(job.return_value.close.call_count, 2)
            s.release_single()

    def test_no_automatic_or_unrequested_engine(self):
        from wizard import Session
        with TemporaryDirectory() as root, patch("wizard.recommend", return_value="light"):
            s = Session(Path(root), discover=False)
            for key in ("auto", "paddle"):
                self.assertRaises(ValueError, s.start, [key], b"frame", small_text=True)
            self.assertRaises(ValueError, s.start, ["windows"], b"frame", compare=True, small_text=True)
            with patch.object(s.install,"settings",return_value={"mode":"auto","engines":["windows"]}):
                self.assertRaises(ValueError, s.start, ["windows"], b"frame", small_text=True)
            self.assertFalse(s.busy)


@unittest.skipUnless(all(find_spec(n) for n in ("PIL","numpy","cv2")), "Image extras")
class SmallText(unittest.TestCase):
    @staticmethod
    def sample(height=10, colour=(30,30,30)):
        import numpy as np
        a = np.full((30,150,3),255,dtype=np.uint8)
        for x in range(12,134,7):
            a[7:7+height,x:x+3] = colour
        return a

    def test_cubic_matches_six_and_maps_boxes(self):
        import cv2
        import numpy as np
        a = self.sample()
        out = preprocess_image(a,mode="small-text")
        self.assertEqual(out.plan.source_box((104,74,122,134)), (12,7,15,17))
        np.testing.assert_array_equal(out.image[32:-32,32:-32],cv2.resize(a,None,fx=6,fy=6,interpolation=2))
        self.assertIs(out,preprocess_image(out,mode="small-text"))

    def test_dividers_are_not_glyphs(self):
        a = self.sample(7)
        a[:,::30] = 0
        out = preprocess_image(a,mode="small-text")
        self.assertEqual((out.plan.scale,out.plan.reason),(4,"small-text-sharp"))

    def test_chroma_and_luminance(self):
        for colour,reason in [((110,140,170),"small-text-colour"),((142,140,138),"small-text-luma"),
                              ((140,140,140),"windows-monochrome")]:
            out = preprocess_image(self.sample(5,colour),mode="small-text")
            self.assertEqual(out.plan.reason,reason)
            self.assertEqual(out.plan.requested,"small-text")
            self.assertEqual(out.plan.source_box((0,0,out.image.shape[1],out.image.shape[0])),(0,0,150,30))

    @staticmethod
    def shaded(bg=255, colour=False):
        import numpy as np
        frame = np.full((24,192,3),bg,np.uint8)
        rng = np.random.default_rng(32)
        for x in range(8,184,6):
            frame[7:12,x:x+3] = rng.integers(117,174,(5,3,1))
            if colour:
                frame[7:12,x:x+3,0] -= 50
                frame[7:12,x:x+3,2] += 50
        return frame

    def test_compression_hint_ignores_empty_and_uniform_blocks(self):
        import numpy as np
        from adaptive_ocr.small_text import _quantized_blocks
        for shape in ((1,60),(96,7),(24,192)):
            self.assertFalse(_quantized_blocks(np.full(shape,250,np.uint8)))

    def test_compressed_pixels_do_not_require_a_jpeg_filename(self):
        import cv2
        a = self.shaded(240)
        ok, data = cv2.imencode(".jpg",a,[cv2.IMWRITE_JPEG_QUALITY,65])
        self.assertTrue(ok)
        decoded = cv2.imdecode(data,1)
        from_jpg = preprocess_image(data.tobytes(),mode="small-text")
        from_png = preprocess_image(cv2.imencode(".png",decoded)[1].tobytes(),mode="small-text")
        self.assertEqual(from_png.plan.reason,"small-text-jpeg")
        self.assertEqual(from_jpg.plan.reason,from_png.plan.reason)
        self.assertEqual(from_png.plan.scale,4)
        self.assertIsNone(from_png.plan.horizontal_scale)

    def test_tinted_bitmap_and_incomplete_install(self):
        import adaptive_ocr.stroke_filter as filters
        restore = filters.restore
        def missing(*args,profile):
            if profile in ("ui","jpeg","bitmap"):
                raise FileNotFoundError(profile)
            return restore(*args,profile=profile)
        grey = self.shaded(230)
        self.assertEqual(preprocess_image(grey,mode="small-text").plan.reason,"small-text-bitmap")
        tinted = grey.copy()
        tinted[:,:,0] -= 12
        self.assertEqual(preprocess_image(tinted,mode="small-text").plan.reason,"small-text-bitmap")
        with patch.object(filters,"restore",side_effect=missing):
            for a,reason in ((tinted,"small-text-luma"),(self.shaded(colour=True),"small-text-colour")):
                p = preprocess_image(a,mode="small-text").plan
                self.assertEqual(p.reason,reason)
                self.assertIsNone(p.horizontal_scale)

    def test_fragments_are_not_stretched(self):
        a = self.shaded(colour=True)
        a[9:12] = 255
        plan = preprocess_image(a,mode="small-text").plan
        self.assertEqual(plan.reason,"small-text-colour")
        self.assertIsNone(plan.horizontal_scale)

    def test_stretched_text_maps_back_to_source(self):
        a = self.shaded(colour=True)
        p = preprocess_image(a,mode="small-text")
        self.assertEqual(p.plan.reason,"small-text-ui")
        self.assertEqual((p.plan.horizontal_scale,p.plan.scale),(6,5))
        self.assertEqual(p.image.shape,(184,1216,3))
        self.assertEqual(p.plan.source_box((80,67,98,92)),(8,7,11,12))

    def test_new_views_are_single_pass_and_review_only(self):
        for a in (self.shaded(230),self.shaded(colour=True)):
            reader = Mock(return_value="Batch 8O-1")
            out = Pipeline(reader,preprocessing="small-text",correction=False).run(a)
            reader.assert_called_once()
            self.assertTrue(out.review_required)
            self.assertEqual(out.text,"Batch 8O-1")

    def test_shadow_and_pale_text_are_not_treated_as_blank(self):
        import numpy as np
        for fg,bg in [(190,255),(154,30)]:
            a = np.where(self.sample() == 255,bg,fg).astype(np.uint8)
            out = preprocess_image(a,mode="small-text")
            self.assertEqual(out.plan.reason,"small-text-contrast")
            self.assertEqual(out.plan.scale,4)

    def test_short_coloured_label_uses_moderate_scale(self):
        badge = self.sample(7,(25,90,160))[:18,:40]
        out = preprocess_image(badge,mode="small-text")
        self.assertEqual(out.plan.scale,2)
        self.assertEqual(out.plan.reason,"small-text-label")

    def test_dense_page_is_bounded(self):
        import numpy as np
        frame = np.tile(self.sample(),(9,4,1))
        out = preprocess_image(frame,mode="small-text")
        self.assertEqual(out.plan.scale,3)
        self.assertLessEqual(out.image.size//3,16_000_000)

    def test_missing_filter(self):
        with patch("adaptive_ocr.stroke_filter.restore",side_effect=FileNotFoundError):
            self.assertEqual(preprocess_image(self.sample(5,(142,140,138)),mode="small-text").plan.reason,
                             "small-text-sharp")

    def test_jpeg_bytes_paths_and_comparison(self):
        from PIL import Image
        src = BytesIO()
        Image.fromarray(self.sample()).save(src,format="JPEG",quality=65)
        data = src.getvalue()
        with TemporaryDirectory() as folder:
            f = Path(folder)/"sample.jpg"
            f.write_bytes(data)
            reader = Mock(return_value="Lot 210")
            p = Pipeline(reader,preprocessing="small-text",correction=False)
            self.assertEqual(p.preprocess(f).png(),p.preprocess(data).png())
            outcome = p.evaluate(f,compare_direct=True)
            self.assertEqual(reader.call_count,2)
            self.assertTrue(outcome.result.review_required)
            self.assertEqual(outcome.result.reading,"Lot 210")
            self.assertEqual(f.read_bytes(),data)
            self.assertRaises(OSError,preprocess_image,data,mode="windows")

    def test_one_external_call_and_no_mutation(self):
        import numpy as np
        a = self.sample()
        original = a.copy()
        def reader(frame):
            frame[:] = 0
            return "S0 21D"
        fn = Mock(side_effect=reader)
        out = Pipeline(fn,preprocessing="small-text",correction=False).run(a)
        fn.assert_called_once()
        self.assertEqual(out.raw,"S0 21D")
        self.assertIn("check-small-text",out.warnings)
        np.testing.assert_array_equal(a,original)

    def test_large_or_blank_uses_unmodified_copy(self):
        import numpy as np
        for a in (np.full((40,100,3),255,np.uint8), np.zeros((10,5000,3),np.uint8)):
            out = preprocess_image(a,mode="small-text")
            self.assertEqual(out.plan.scale,1)
            self.assertFalse(np.shares_memory(a,out.image))
            np.testing.assert_array_equal(a,out.image)

    def test_code_lines_keep_the_engine_reading(self):
        reader = Mock(return_value="Batch 8BB715 optional arqument.\r\nThe optional arqument is missing.")
        result = Pipeline(reader,preprocessing="small-text").run(self.sample())
        reader.assert_called_once()
        self.assertIn("check-identifier",result.warnings)
        self.assertEqual(result.text,"Batch 8BB715 optional arqument.\r\nThe optional argument is missing.")
        self.assertEqual(result.raw,reader.return_value)
        self.assertTrue(result.review_required)

    def test_explicit_protected_spans_are_additive(self):
        from adaptive_ocr.small_text import identifier_lines
        text = "工单 20\nThe optional arqument is missing.\nZIOIB"
        self.assertEqual([text[a:b] for a,b in identifier_lines(text)],["工单 20","ZIOIB"])
        i = text.index("arqument")
        result = Pipeline(lambda frame:text,preprocessing="small-text").run(
            self.sample(),protected_spans=[(i,i+8)])
        self.assertEqual(result.text,text)

    def test_risky_line_never_silently_changes_in_worker(self):
        import worker
        value = "Code 10Z\nSales"
        result = worker.read_page(Mock(),"windows",{},self.sample(),"read",
                                  lambda *args:nullcontext(lambda frame:value),small_text=True)
        self.assertEqual(result["protected_lines"],((0,8),))
        self.assertIn("check-identifier",result["warnings"])
        self.assertEqual(result["text"],value)

    def test_missing_detail_weights_reuse_b21_jpeg_filter(self):
        import cv2
        import numpy as np
        from adaptive_ocr import small_text, stroke_filter
        frame = cv2.imdecode(cv2.imencode(".jpg", self.shaded(240),
                              [cv2.IMWRITE_JPEG_QUALITY,65])[1],1)
        expected, _ = small_text.prepare(frame,legacy=True)
        restore = stroke_filter.restore
        def fallback(*args,profile):
            if profile=="jpeg_detail":
                raise FileNotFoundError(profile)
            return restore(*args,profile=profile)
        with patch.object(stroke_filter,"restore",side_effect=fallback):
            np.testing.assert_array_equal(expected,small_text.prepare(frame)[0])

    def test_thin_strips_retain_prior_geometry(self):
        import numpy as np
        from adaptive_ocr.small_text import prepare
        frame=self.shaded(238)[4:14]
        v,p=prepare(frame)
        before,plan=prepare(frame,legacy=True)
        self.assertEqual(p,plan)
        np.testing.assert_array_equal(v,before)

    def test_comparison_preserves_the_prior_reading_on_conflict(self):
        import worker
        import cv2
        frame = cv2.imdecode(cv2.imencode(".jpg",self.shaded(240),
                              [cv2.IMWRITE_JPEG_QUALITY,65])[1],1)
        fn = Mock(side_effect=["ID 208808", "ID 208B08"])
        result = worker.read_page(Mock(),"windows",{},frame,"read",
                                  lambda *args:nullcontext(fn),small_text="verify")
        self.assertEqual(fn.call_count,2)
        self.assertEqual(result["text"],"ID 208B08")
        self.assertEqual(result["raw"],"ID 208B08")
        self.assertEqual(result["id_comparison"]["candidate"],"ID 208808")
        self.assertEqual(result["protected_lines"],((0,9),))
        self.assertIn("check-id-conflict",result["warnings"])

    def test_comparison_deduplicates_identical_views(self):
        import worker
        fn = Mock(return_value="AB12")
        result = worker.read_page(Mock(),"windows",{},self.sample(),"read",
                                  lambda *args:nullcontext(fn),small_text="verify")
        fn.assert_called_once()
        self.assertTrue(result["id_comparison"]["matches"])
        self.assertEqual(result["id_comparison"]["calls"],1)

    def test_worker_precedes_history_and_requires_review(self):
        import worker
        install = Mock()
        acquire = Mock(return_value=nullcontext(lambda frame:"AB12"))
        with patch("setup_core.processing_history",side_effect=AssertionError):
            out = worker.read_page(install,"windows",dict(processing_project="p"),
                                   self.sample(),"read",acquire,small_text=True)
        self.assertEqual(out["text"],"AB12")
        self.assertTrue(out["review"])
        self.assertEqual(out["scale"],6)
        acquire.assert_called_once()
