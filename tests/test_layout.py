"""No model download, no image package, no reference text in the layout pass."""
from pathlib import Path
import json
import math
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import OCRLine, review_layout, ink_bands, paddle_lines


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.ab = [OCRLine("bottom", (3, 21, 67, 31), .96),
                   OCRLine("top", (5, 1, 60, 11), .98)]
        self.ink = [(6, 3, 60, 9), (5, 13, 57, 19), (5, 23, 67, 29)]

    def test_sort_preserves_raw_and_repeated_words(self):
        lines = self.ab+[OCRLine("top", (70, 2, 84, 11))]
        r = review_layout(lines)
        self.assertEqual(r.raw, "bottom\ntop\ntop")
        self.assertEqual(r.order, ((1, 2), (0,)))
        self.assertEqual(r.ordered, "top top\nbottom")
        self.assertEqual(r.text, r.ordered)

    def test_vertical_spacing_is_not_evidence(self):
        r = review_layout(self.ab, bands=self.ink[::2], retry=lambda q: ("fake", 1))
        self.assertEqual(r.text, "top\nbottom")
        self.assertFalse(r.decisions)
        self.assertFalse(review_layout(self.ab).decisions)

    def test_missing_requires_pixels_and_evidence(self):
        plan = review_layout(self.ab, bands=self.ink)
        row, = plan.decisions
        self.assertEqual((row.status, row.request.reason, row.request.box),
                         ("review", "missing", self.ink[1]))
        self.assertEqual(plan.text, "top\nbottom")
        result = review_layout(self.ab, bands=self.ink, retry=lambda q: ("middle", .91))
        self.assertEqual(result.text, "top\nmiddle\nbottom")
        self.assertEqual(result.raw, plan.raw)
        self.assertEqual(result.decisions[0].status, "suggestion")

    def test_preserve_blank_lines_and_rules(self):
        self.assertEqual(ink_bands(bytes([255])*200, 20, 10), ())
        single = bytes([255])*60+bytes(20)+bytes([255])*120
        self.assertFalse(ink_bands(single, 20, 10))
        self.assertFalse(review_layout([]).text)

    def test_dark_background_and_boundary(self):
        gray = b"".join(bytes([0, 0, 0, 0, 0, 0, 255, 255]) for _ in range(5))
        self.assertEqual(ink_bands(gray, 8, 5), ((0,0,6,5),))
        self.assertEqual(ink_bands(bytes(255-c for c in gray), 8, 5, dark=True), ((0,0,6,5),))

    def test_missing_at_edges(self):
        r = review_layout([OCRLine("middle", self.ink[1])], bands=self.ink,
                          retry=lambda q: ("above" if q.box[1] < 10 else "below", .99))
        self.assertEqual(r.text, "above\nmiddle\nbelow")

    def test_budget_is_per_block(self):
        calls = []
        def read(q):
            calls.append(q)
            return ("recovered", .95)
        r = review_layout([], bands=self.ink, retry=read, max_retries=1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(r.text, "recovered")
        self.assertEqual([d.status for d in r.decisions], ["suggestion", "deferred", "deferred"])
        self.assertFalse(review_layout([], bands=self.ink, retry=read, max_retries=0).text)
        self.assertEqual(len(calls), 1)

    def test_protected_box_never_sent(self):
        calls = []
        r = review_layout(self.ab, bands=self.ink, protected_boxes=[(6, 13, 10, 17)], retry=calls.append)
        self.assertFalse(calls)
        self.assertFalse(r.decisions)
        self.assertEqual(r.text, "top\nbottom")

    def test_partial_line_requires_anchors(self):
        lines = [OCRLine("alpha", (0, 0, 30, 10)), OCRLine("omega", (90, 1, 135, 11))]
        def check(value):
            return review_layout(lines, bands=[(0, 1, 134, 10)], retry=lambda _: (value,.96))
        r = check("alpha beta omega")
        self.assertEqual(r.text, "alpha beta omega")
        self.assertEqual(r.decisions[0].request.reason, "partial")
        self.assertEqual(check("entirely unrelated").text, "alpha omega")
        self.assertEqual(check("alpha").text, "alpha omega")

    def test_weak_is_opt_in(self):
        def check(value, confidence=.97, enabled=True):
            return review_layout([OCRLine("the nodel", (1, 3, 80, 14), .78)],
                                 bands=[(2, 4, 78, 12)], retry_weak=enabled,
                                 retry=lambda _: (value, confidence))
        self.assertEqual(check("the model", enabled=False).text, "the nodel")
        self.assertEqual(check("the mode").text, "the nodel")
        self.assertEqual(check("the model", .80).text, "the nodel")
        self.assertEqual(check("the nodel5").text, "the nodel")
        self.assertEqual(check("the model").text, "the model")

    def test_no_character_loss_or_digit_swap(self):
        for before, after in [("不要跳出循环", "不要出循环"), ("limit 123", "limit 124")]:
            r = review_layout([OCRLine(before, self.ink[0], .79)], bands=self.ink[:1],
                              retry=lambda _: (after, .99), retry_weak=True)
            self.assertEqual(r.text, before)
            self.assertEqual(r.decisions[0].status, "review")

    def test_exception_and_invalid_score(self):
        def fail(_):
            raise OSError("private filename")
        for fn in [fail, lambda _: ("x", math.nan), lambda _: (None, .9)]:
            result = review_layout(self.ab, bands=self.ink, retry=fn)
            self.assertEqual(result.decisions[0].status, "failed")
            self.assertNotIn("private", repr(result))
            self.assertEqual(result.text, result.ordered)

    def test_reject_bad_readings(self):
        for word, score in [("A", .99), ("two\nlines", .99), ("noise", .82), ("", .99)]:
            r = review_layout([], bands=self.ink[:1], retry=lambda _: (word, score))
            self.assertEqual(r.text, "")
            self.assertEqual(r.decisions[0].status, "review")

    def test_bounds_and_options(self):
        for bad in [(1, 2, 1, 4), (1, 2, 4), (-1, 0, 3, 4), (1, True, 3, 4)]:
            with self.assertRaises(ValueError):
                OCRLine("ok", bad)
        for args in [dict(max_retries=True), dict(max_retries=-1), dict(retry_weak=1),
                     dict(bands=self.ink*2), dict(retry="model")]:
            with self.assertRaises(ValueError):
                review_layout(self.ab, **args)
        with self.assertRaises(ValueError):
            ink_bands(b"tiny", 3, 4)
        with self.assertRaises(ValueError):
            OCRLine("a\nb", self.ink[0])

    def test_adapter(self):
        raw = dict(rec_boxes=[[0.1, 0, 15.5, 10]], rec_texts=["one"], rec_scores=[.76])
        self.assertEqual(paddle_lines(raw)[0].box, (0, 0, 16, 10))
        with self.assertRaises(ValueError):
            paddle_lines(dict(raw, rec_scores=[]))

    def test_standalone_cli(self):
        args = [sys.executable, "-I", "-B", str(SCRIPTS/"layout.py"), "-"]
        data = (ROOT/"examples/layout.json").read_bytes()
        obj = json.loads(subprocess.check_output(args, input=data))
        self.assertEqual(obj["text"], "First part\nSecond line")
        self.assertTrue(subprocess.run(args, input=b'{"image":"ignored.png"}', capture_output=True).returncode)


if __name__ == "__main__":
    unittest.main()
