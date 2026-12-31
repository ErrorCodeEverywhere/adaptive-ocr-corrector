"""No benchmark answer is needed to test conflicts on short labelled records."""
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import ImageResult, OCRLine, paddle_guard, paddle_review


def page(lines, preview=None):
    boxes = tuple(OCRLine(text, (1, 2+i*12, 80, 12+i*12), .96) for i, text in enumerate(lines))
    return ImageResult("\n".join(lines), "\n".join(preview or lines), None, boxes, None, True, ("initial",))


def read(text, confidence=.98):
    return dict(rec_text=text, rec_score=confidence)


class Criteria(unittest.TestCase):
    def test_comparison_only_on_single_digit_conflicts(self):
        original = "Force: -21.30 N"
        self.assertTrue(paddle_guard._number_conflict(original, "Force: -27.30 N"))
        for change in ("Force: +27.30 N", "Flow: -27.30 N", "Force: -27.30 mN",
                       "Force: -27.35 N", "Force: -2.130 N", "Force: -21.30 N"):
            self.assertFalse(paddle_guard._number_conflict(original, change))

    def test_native_scale_support(self):
        raw = "Depth: 21.40 cm"
        self.assertTrue(paddle_guard._same_number(raw, [read(raw), read(raw, .88)]))
        self.assertFalse(paddle_guard._same_number(raw, [read(raw)]))
        self.assertFalse(paddle_guard._same_number(raw, [read(raw, .9)] * 2))
        self.assertFalse(paddle_guard._same_number(raw, [read(raw), read("Depth: 21.48 cm")]))

    def test_reject_multiple_codes(self):
        self.assertIsNone(paddle_guard._unique_id(["Lot: DT-831", "Part ID: DT-831"]))
        self.assertIsNone(paddle_guard._unique_id(["Total: 18.2 m", "Lot: x"]))

    def test_measurement_label_guard(self):
        lines = ["Depxh: +54.05 m"]
        paddle_guard._preserve_measurement_key(["Depth: +54.05 m"], lines)
        self.assertEqual(lines, ["Depth: +54.05 m"])
        changed = ["Depxh: +54.15 m"]
        paddle_guard._preserve_measurement_key(lines, changed)
        self.assertEqual(changed, ["Depxh: +54.15 m"])

    def test_no_extra_step_for_large_images(self):
        result = page(["Lot: CQ-610", "Rate: 12.35 Hz"])
        with patch.object(paddle_guard, "protect", side_effect=AssertionError):
            for shape, height in [((800, 600), 8), ((60, 100), 12), ((60, 100), None)]:
                self.assertIs(paddle_review.preserve_direct(None, SimpleNamespace(shape=shape),
                                                          height, [result], result), result)


@unittest.skipUnless(find_spec("cv2") and find_spec("numpy"), "image extras")
class ShortRecords(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame = np.full((64, 110, 3), 250, np.uint8)

    def test_enlargement_keeps_new_fields_and_original_evidence(self):
        first = page(["Lot: 0R-551", "Bay 24"])
        zoom = page(["Lot: OR-551", "Depth: 2.35 m", "Bay 24"])
        with patch.object(paddle_guard, "_native_rows", return_value=[]):
            result = paddle_guard.protect(None, self.frame, first, zoom, enlarged=True)
        self.assertEqual(result.raw, first.raw)
        self.assertEqual(result.lines, first.lines)
        self.assertIn("Lot: 0R-551\nDepth: 2.35 m", result.text)
        self.assertTrue(result.review_required)
        self.assertEqual(result.warnings, ("initial", "check-paddle-views"))

    def test_two_crops_can_support_a_valid_prefix_repair(self):
        first = page(["Lot: XE-603", "Bay 24"])
        zoom = page(["Lot: XB-603", "Load: +1.02 N"])
        with patch.object(paddle_guard, "_native_rows", return_value=[read("Lot: XB-603")] * 2):
            result = paddle_guard.protect(None, self.frame, first, zoom, enlarged=True)
        self.assertEqual(result.text, zoom.text)
        self.assertEqual(result.raw, first.raw)

    def test_isolated_reread_requires_exact_digit_sequence(self):
        first = page(["Lot: DE-655", "Rack 40"])
        zoom = page(["Lot: D0-655", "Depth: +24.66 cm"])
        with patch.object(paddle_guard, "_visual_vote", return_value=False), \
             patch.object(paddle_guard, "_native_rows", return_value=[]), \
             patch.object(paddle_guard, "_restore", return_value=self.frame):
            for second, expected in (("D0-655", "D0-655"), ("D0-656", "DE-655")):
                with patch.object(paddle_guard, "_isolated_reads",
                                  return_value=iter([read("D0-655"), read(second)])):
                    result = paddle_guard.protect(None, self.frame, first, zoom, enlarged=True)
                self.assertIn("Lot: "+expected, result.text)
                self.assertIn("Depth: +24.66 cm", result.text)

    def test_prefix_protection_does_not_force_the_first_read(self):
        first = page(["Lot: SD-928", "Bay 4"])
        zoom = page(["Lot: S0-928", "Speed: 3.22 m"])
        with patch.object(paddle_guard, "_visual_vote", return_value=True):
            result = paddle_guard.protect(None, self.frame, first, zoom, enlarged=True)
        self.assertEqual(result.text, zoom.text)
        self.assertEqual(result.raw, first.raw)

    def test_missing_model_leaves_original_evidence(self):
        first = page(["Part ID: 0X-402", "Bay 4"])
        enlarged = page(["Part ID: OX-402", "Rate: +1.25 Hz"])
        with patch.object(paddle_guard, "_restore", side_effect=FileNotFoundError), \
             patch.object(paddle_guard, "_native_rows", return_value=[]):
            kept = paddle_guard.protect(None, self.frame, first, enlarged, enlarged=True)
        self.assertIn("0X-402", kept.text)
        self.assertEqual(kept.raw, first.raw)

    def test_do_not_change_other_code_or_moved_row(self):
        first = page(["Tag: KT-211", "Bay 42"])
        for rows in (["Lot: BX-890", "Note"], ["Note", "Tag: KT-218"]):
            zoom = page(rows)
            self.assertIs(paddle_guard.protect(None, self.frame, first, zoom, enlarged=True), zoom)

    def test_letter_in_numeric_suffix(self):
        first = page(["Lot: XT-833", "Bay 11"])
        zoom = page(["Lot: XT-83B", "Depth: 2.12 m"])
        fixed = paddle_guard.protect(None, self.frame, first, zoom, enlarged=True)
        self.assertEqual(fixed.text, "Lot: XT-833\nDepth: 2.12 m")

    def test_disputed_value_uses_native_views_only_when_font_abstains(self):
        original = ["Lot: XT-833", "Force: -82.28 N"]
        first = page(original)
        preview = page(original, [original[0], "Force: -82.26 N"])
        with patch.object(paddle_guard, "_native_rows", return_value=[read(original[1])] * 2):
            result = paddle_guard.protect(None, self.frame, first, preview)
        self.assertEqual(result.text, first.text)
        with patch.object(paddle_guard, "_visual_vote", return_value=False), \
             patch.object(paddle_guard, "_native_rows", side_effect=AssertionError):
            self.assertIs(paddle_guard.protect(None, self.frame, first, preview), preview)
