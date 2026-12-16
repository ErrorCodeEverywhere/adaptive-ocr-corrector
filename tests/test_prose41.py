"""Keep the preview auditable and protect numeric and literal input."""
from pathlib import Path
import sys
import unittest
from importlib.util import find_spec
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import ImageResult, OCRRouter
from adaptive_ocr.quotation import quote_preview


class Reader:
    def __init__(self, *values):
        self.values = iter(values)

    def read(self, frame, *, mode):
        text = next(self.values)
        return ImageResult(text, text, None, (), None, False)


class Syntax(unittest.TestCase):
    def test_ambiguous_and_literal_cases(self):
        examples = ['"Read the answer at 2.5 mV."', '"Copy this string with {braces}."',
                    '"Section one ends with a question?', '"Yes."', '"This string is literal code";',
                    '“The quote is already complete.”', 'Note "do not recast internal strings."']
        for text in examples:
            with self.subTest(text=text):
                self.assertEqual(quote_preview(None, text, 14)[0], text)

    def test_wrong_pair_direction_is_only_flagged(self):
        s = '"The first sentence ends here.“'
        self.assertEqual(quote_preview(None, s, 14), (s, ("check-quote-pair",)))


@unittest.skipUnless(all(find_spec(x) for x in ("cv2", "PIL", "numpy")), "Optional image packages")
class PageTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np = np
        self.text = '"Take the path that leads to the hill."'
        self.out = '“Take the path that leads to the hill.”'

    def block(self, height=12, curved=False):
        frame = self.np.full((72, 290, 3), 255, self.np.uint8)
        for y, step in enumerate([1,0,0,0] if curved else [0]*4):
            for x in [2,5]:
                frame[y+2,x+step] = 0
        for x in range(11,275,8):
            for y in range(2, 70-height, height+5):
                frame[y:y+height,x:x+4] = 0
        return frame

    def test_strokes_and_resolution_guard(self):
        for color in (False, True):
            for curved in (True, False):
                frame = self.block(curved=curved)
                if color:
                    frame = 255 - frame
                t, flags = quote_preview(frame, self.text, 12)
                self.assertEqual(t, self.out if curved else self.text)
                self.assertEqual(bool(flags), curved)
                for height in (None, 8, 90):
                    self.assertEqual(quote_preview(frame, self.text, height)[0], self.text)

    def test_only_the_first_pair(self):
        t, flags = quote_preview(self.block(curved=True), self.text+" "+self.text, 12)
        self.assertEqual(t, self.out+" "+self.text)
        self.assertIn("quote-preview", flags)

    def test_one_threshold_is_insufficient(self):
        frame = self.block(curved=True)
        frame[2] = self.np.where(frame[2]==0, 185, 255)
        self.assertEqual(quote_preview(frame,self.text,12)[0],self.text)

    def test_preserve_raw_and_region(self):
        frame=self.np.concatenate([self.block(curved=True),
                                   self.np.full((72,60,3),255,self.np.uint8),self.block()],axis=1)
        with OCRRouter({"glm-ocr":Reader(self.text,self.text)}) as router:
            r=router.read_page(frame, smart=True)
        self.assertEqual(r.decision,"split-columns")
        self.assertEqual(r.raw,self.text+"\n\n"+self.text)
        self.assertEqual(r.text,self.out+"\n\n"+self.text)
        self.assertEqual(r.regions[0].result.text,self.text)
        self.assertIn("quote-preview",r.warnings)
        self.assertTrue(r.review_required)

    def test_tiny_paragraph_keeps_review(self):
        for h in (8, 9, 12):
            with OCRRouter({"glm-ocr":Reader("Simple words fill the entire page")}) as router:
                r=router.read_page(self.block(height=h), smart=True)
            self.assertEqual(r.review_required, h<9)
            self.assertEqual("check-small-text" in r.warnings, h<9)

    def test_mixed_quotes_keep_review(self):
        with OCRRouter({"glm-ocr":Reader('A “quote with no clear ending')}) as router:
            r=router.read_page(self.block(),smart=True)
        self.assertTrue(r.review_required)
        self.assertIn('check-quote-pair',r.warnings)

    def test_proof_of_no_cut(self):
        from adaptive_ocr.mixed_page import _parts
        frame=self.np.full((45,150,3),255,self.np.uint8)
        for y in (3,15,27):
            frame[y:y+9,4:142:4]=0
        with patch("adaptive_ocr.mixed_page._letter_height",side_effect=AssertionError):
            boxes,flags=_parts(frame,16,signals=set())
        self.assertEqual(boxes,[((0,0,150,45),"")])
        self.assertIn("single-region",flags)

    def test_dark_background_including_even_split(self):
        from adaptive_ocr.adaptive import _dark_background
        for data in ([1,128],[1,255],[127,128],[127,255],[0,255,255],[0,0,128]):
            a=self.np.array(data,dtype=self.np.uint8)
            self.assertIs(_dark_background(a), bool(self.np.median(a) < 128))

    def test_numpy_scalar_count_is_accepted_by_layout(self):
        from adaptive_ocr.adaptive import _classify, _dark_background
        original = self.np.count_nonzero
        def scalar_count(values):
            return self.np.int64(original(values))
        with patch.object(self.np, "count_nonzero", side_effect=scalar_count):
            for image in (self.block(), 255 - self.block()):
                self.assertIs(type(_dark_background(image[:, :, 0])), bool)
                self.assertIsNotNone(_classify(image, "auto")[1])

    def test_single_reader_page_cli(self):
        import contextlib
        import io
        import json
        import tempfile
        from PIL import Image
        from adaptive_ocr import image_cli
        with tempfile.TemporaryDirectory() as root:
            photo = Path(root)/"sample.png"
            Image.fromarray(self.block()).save(photo)
            for name in ("windows", "tesseract-js"):
                for strict in (True, False):
                    raw = "The entire passage is visible here."
                    engine = contextlib.nullcontext(Reader(raw))
                    args = ["image", str(photo), "--engine", name, "--page", "--smart"]
                    result = io.TextIOWrapper(io.BytesIO(), encoding="utf8")
                    if strict:
                        args.append("--strict-review")
                    with patch.object(image_cli, "_reader", return_value=engine), \
                            patch.object(sys, "argv", args), contextlib.redirect_stdout(result):
                        image_cli.main()
                    page = json.loads(result.buffer.getvalue())
                    self.assertEqual(page["review_required"],strict)
                    self.assertEqual(page["text"],raw)
                    self.assertEqual(page["regions"][0]["result"]["primary"],name)

    def test_single_reader_page_rejects_ambiguous_options(self):
        import contextlib
        import io
        from adaptive_ocr import image_cli
        for opts in (["--mode","direct"],["--reader","model"],["--max-retries","1"],
                     ["--strategy","accurate"],["--text"]):
            args=["image", __file__, "--engine", "windows", "--page", *opts]
            with patch.object(sys,"argv",args), contextlib.redirect_stderr(io.StringIO()):
                self.assertRaises(SystemExit,image_cli.main)
