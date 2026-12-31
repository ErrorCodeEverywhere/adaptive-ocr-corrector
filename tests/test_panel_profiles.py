"""Bounded visual checks on candidates from a single PP-OCRv5 reader."""
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import ImageResult, paddle_review
from adaptive_ocr.panel import _lost_strokes


def observation(text):
    return dict(rec_text=text, rec_score=.99)


class Guards(unittest.TestCase):
    def test_no_change_without_value_agreement(self):
        proposed = observation("Serial: MK-103")
        single = observation("MK-103")
        self.assertEqual(_lost_strokes("MK-183", proposed, proposed, [single]), "MK-103")
        self.assertIsNone(_lost_strokes("MK-183", proposed, proposed, []))
        self.assertIsNone(_lost_strokes("MK-183", proposed, observation("Serial: MK-183"), [single]))
        self.assertIsNone(_lost_strokes("MK-183", proposed, proposed, [observation("NK-103")]))
        self.assertIsNone(_lost_strokes("MK-883", proposed, proposed, [single]))

    def test_skip_other_models_and_large_print(self):
        class Frame:
            shape = (70, 140, 3)
        marker = object()
        with patch.object(paddle_review, "_review_crop", return_value=marker):
            for height, vision in ((7, True), (16, False), (None, False)):
                result = paddle_review.review_crop(None, Frame(), height, vision=vision)
                self.assertIs(result, marker)


@unittest.skipUnless(find_spec("numpy"), "requires image extras")
class Profiles(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from adaptive_ocr import panel_profiles
        self.np = np
        self.check = panel_profiles
        self.frame = np.zeros((65, 134, 3), dtype=np.uint8)

    def result(self, text):
        return ImageResult(text, text, None, (), None, False, ("initial",))

    def test_archive_and_candidates(self):
        lookup, data = self.check._library()
        self.assertEqual(data.shape[1], 2)
        self.assertEqual(data.dtype, self.np.uint8)
        for original, alternative in (("W", "VV"), ("Y", "YY"), ("S0", "SO"), ("10", "I0")):
            options = self.check._alternatives(original)
            self.assertIn(original+"-", options)
            self.assertIn(alternative+"-", options)
            self.assertTrue(options <= set(lookup))
        for invalid in ("", "A-7", "Long", "1.0", "μ"):
            self.assertFalse(self.check._alternatives(invalid))

    def test_reject_tie_and_missing_evidence(self):
        # Even a perfect match must abstain when the alternative looks identical.
        crop = self.np.ones((6, 5), dtype=self.np.float32)
        h, features = self.check.profile(crop)
        entry = self.np.array([[0, h, 5, 0]]), self.np.array([0])
        with patch.object(self.check, "_library", return_value=({"W-": entry, "VV-": entry}, features)):
            self.assertIsNone(self.check._match(crop, ["W-", "VV-"], False))
            self.assertIsNone(self.check._match(crop, ["W-", "VV-"], True))
            self.assertIsNone(self.check._match(crop, ["W-"], False))

    def test_no_unlabelled_or_multiple_changes(self):
        for source in ("X: W-402\nRate: 2.34 Hz", "Part ID: W-402\nRate: 2.34 Hz\nLoad: 1.00 m",
                       "Batch: W-402\nComment only", "Batch: W-402\tRate: 2.34 Hz"):
            first = self.result(source)
            with patch.object(self.check, "_bands", side_effect=AssertionError):
                self.assertIs(self.check.review_fields(self.frame, first), first)

    def test_shape_changes_only_the_preview(self):
        first = self.result("Lot: W-402\nLoad: -1.02 mV")
        with patch.object(self.check, "_bands", return_value=([self.frame]*2, False)), \
             patch.object(self.check, "_after_label", return_value=self.frame), \
             patch.object(self.check, "_match", return_value="VV-"):
            updated = self.check.review_fields(self.frame, first)
        self.assertEqual(updated.text, "Lot: VV-402\nLoad: -1.02 mV")
        self.assertEqual(updated.raw, first.raw)
        self.assertEqual(updated.lines, first.lines)
        self.assertTrue(updated.review_required)
        self.assertIn("initial", updated.warnings)
        self.assertIn("check-paddle-views", updated.warnings)

    def test_blank_grayscale_and_missing_table(self):
        first = self.result("Serial: T0-231\nLimit: +4.78 kg")
        self.assertIs(self.check.review_fields(self.frame, first), first)
        self.frame[10:17, 5:100:2] = 255
        self.frame[35:42, 5:100:2] = 255
        self.assertIs(self.check.review_fields(self.frame, first), first)
        with patch.object(paddle_review, "_review_crop", return_value=first), \
             patch.object(self.check, "review_fields", side_effect=FileNotFoundError):
            self.assertIs(paddle_review.review_crop(None, self.frame, 7, vision=False), first)
