"""Tests for image-supported, reversible checks on short PP-OCRv5 records."""
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import ImageResult, paddle_review


class RoutingTests(unittest.TestCase):
    def test_skip_only_unimportant_note_disagreement(self):
        first = ["Part ID: H0-327", "Force: +24.50 N", "Shelf: Red 52"]
        other = [*first[:2], "SheIf: Red 52"]
        self.assertTrue(paddle_review._targets_agree(first, other))
        for i, change in enumerate(("Part ID: HO-327", "Force: -24.50 N", "Shelf: Red 57")):
            altered = other.copy()
            altered[i] = change
            self.assertFalse(paddle_review._targets_agree(first, altered))
        self.assertFalse(paddle_review._targets_agree(first, other[:-1]))
        self.assertFalse(paddle_review._targets_agree(first[1:], other[1:]))

    def test_do_not_drop_flags_if_not_eligible(self):
        frame = SimpleNamespace(shape=(75, 145, 3))
        failed = ImageResult("text", "text", None, (), None, True, ("paddle-retry-failed",))
        self.assertIs(paddle_review.fit_preview(frame, failed, 6), failed)
        self.assertIsNone(paddle_review.fit_preview(frame, None, 6))
        self.assertIs(paddle_review.fit_preview(frame, failed, 14), failed)


@unittest.skipUnless(find_spec("numpy"), "image extras required")
class FitTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from adaptive_ocr import panel_fit
        self.fit = panel_fit
        self.np = np
        self.frame = np.full((54, 120, 3), 242, dtype=np.uint8)

    @staticmethod
    def result(source, preview=None):
        return ImageResult(source, preview or source, None, (), None, True, ("initial",))

    def test_measurement_table_shapes(self):
        alphabet, moments, width = self.fit._library()
        self.assertEqual(len(alphabet), len(set(alphabet)))
        self.assertEqual(moments.shape, (216, len(alphabet), 8, 16, 3))
        self.assertEqual(width.shape, moments.shape[:2])
        self.assertTrue((width > 0).all() and (width < 16).all())

    def test_candidate_set_limits(self):
        self.assertTrue({"NV", "VU", "W", "VW"} <= set(self.fit._prefixes("W")))
        self.assertIn("0A", self.fit._prefixes("OA"))
        self.assertIn("GI", self.fit._prefixes("Gl"))
        self.assertIn("PI", self.fit._prefixes("Pl"))
        self.assertNotIn("1L", self.fit._prefixes("IL"))
        self.assertEqual(set(self.fit._counter("9188")), {"9108", "9180"})
        self.assertEqual(list(self.fit._points("2.112")), ["2.112"])

    def test_weak_match_and_tie_do_not_replace_valid_id(self):
        old, new = "Lot: BK-6472", "Lot: 0K-6472"
        for errors in [[(.015, new), (.019, old)], [(.005, new), (.0051, old)], []]:
            with patch.object(self.fit, "_rank", return_value=errors):
                self.assertEqual(self.fit._choose(None, 0, old, [new], .009), old)

    def test_require_consistent_original_id(self):
        original = "Part ID: KQ-9178"
        damaged = "Part ID: KQ-9176"
        with patch.object(self.fit, "_rank", return_value=[(.001, original), (.003, damaged)]):
            self.assertEqual(self.fit._original_number(None, 0, original, damaged), original)
            for other in ("Part ID: KQ-9116", "Part ID: KO-9176"):
                self.assertEqual(self.fit._original_number(None, 0, original, other), other)
        with patch.object(self.fit, "_rank", return_value=[(.001, original), (.0012, damaged)]):
            self.assertEqual(self.fit._original_number(None, 0, original, damaged), damaged)

    def test_intact_label_preserves_raw_and_review(self):
        raw = "Probe ID: VG-2203\nLevel: +16.95 kPa"
        previous = self.result(raw, raw.replace("Probe", "Probc"))
        result = self.fit.check(self.frame, previous)
        self.assertEqual(result.raw, raw)
        self.assertEqual(result.text, raw)
        self.assertIn("initial", result.warnings)
        self.assertIn("check-paddle-views", result.warnings)
        self.assertTrue(result.review_required)
        self.assertEqual(self.fit._original_label("Probe ID: VG-2203", "Probc ID: VG-2208"),
                         "Probc ID: VG-2208")

    def test_reject_mixed_layout_or_unsupported_notation(self):
        for raw in ("Part ID: H0-123\nLoad: 1e-3 N", "Lot: H0-100\nLoad: 3-4 kg",
                    "Lot: H0-101\nLoad: 1.00 N\nDepth: +2.00 m", "Serial: H0-303\tRate: 2.3 V",
                    "Lot: AA-327\nLot: BB-125\nForce: 80.71 N"):
            first = self.result(raw)
            with patch.object(self.fit, "_rows", side_effect=AssertionError):
                self.assertIs(self.fit.check(self.frame, first), first)

    def test_no_missing_resource_failure(self):
        first = self.result("Part ID: RX-344\nDepth: -4.61 m")
        with patch.object(self.fit, "check", side_effect=FileNotFoundError):
            self.assertIs(paddle_review.fit_preview(self.frame, first, 6), first)

    def test_grayscale_and_blank_rows(self):
        self.assertIsNone(self.fit._rows(self.frame, 2))
        self.frame[3:12, 10:105:2, :] = 0
        self.frame[23:32, 10:105:2, :] = 0
        self.assertIsNone(self.fit._rows(self.frame, 2))
        self.frame[3:12, 10:105:2, 0] = 120
        self.assertIsNone(self.fit._rows(self.frame, 3))
        self.assertEqual(len(self.fit._rows(self.frame, 2)[1]), 2)
