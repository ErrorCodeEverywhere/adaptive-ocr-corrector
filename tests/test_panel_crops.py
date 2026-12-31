"""Regression guards for selected PP-OCRv5 row and field retries."""
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr.panel import (
    _NUMBER, _check_suffix, _choice, _isolated_reads, _recover_role, _signed_decimal,
)


def read(value, score=.99):
    return {"rec_text": value, "rec_score": score}


class FieldTests(unittest.TestCase):
    def test_corrupted_unit_keeps_single_character_recovery(self):
        raw = "Leve1: 15.52 #"
        self.assertEqual(_choice(raw, .95, [read("Level: 15.52 m", .94)] * 2, False),
                         "Level: 15.52 m")
        self.assertEqual(_choice(raw, .95, [read("Level: 15.52 mV", .94)] * 2, False), raw)

    def test_role_repair_cannot_overwrite_ambiguous_code(self):
        reads = [read("Part ID: M0-527")] * 2
        self.assertEqual(_recover_role("Part D", "MO-527", reads), "Part ID: MO-527")
        self.assertIsNone(_recover_role("Part D", "MO-528", reads))
        self.assertIsNone(_recover_role("Part D", "M0-527", reads))
        self.assertIsNone(_recover_role("Part D", "MO-527", reads[:1]))

    def test_double_requires_two_isolated_reads_with_same_suffix(self):
        def check(*items):
            return _check_suffix("R-315", .94, (), iter(items))
        self.assertEqual(check(read("RR-315"), read("RR-315")), "RR-315")
        self.assertIsNone(check(read("RR-315")))
        self.assertIsNone(check(read("RR-315"), read("RR-315", .91)))
        for proposal in ("RR-316", "VR-315", "R-315", "RR-315A"):
            self.assertIsNone(check(read(proposal), read(proposal)))

    def test_protect_confident_and_mixed_prefixes(self):
        for raw, proposed, score in [
                ("Z-312", "ZZ-312", .98), ("Z0-312", "ZO-312", .95),
                ("ZO-312", "Z0-312", .93), ("10-413", "IO-413", .94)]:
            reads = [read("Item ID: "+proposed)] * 2
            self.assertIsNone(_check_suffix(raw, score, reads, iter([read(proposed)] * 2)))

    def test_case_difference_keeps_exact_observation(self):
        full = read("Part ID: FY-3034")
        weak = read("Part ID: Fy-3034")
        def check(*pair):
            return _check_suffix("FY-3834", .94, pair, iter([read("FY-3034")]))
        self.assertEqual(check(full, weak), "FY-3034")
        self.assertIsNone(check(weak, weak))
        self.assertIsNone(check(full, read("Part ID: FY-3037")))
        self.assertIsNone(check(full))

    def test_repeated_digit_changes_require_weak_original(self):
        data = [read("Lot: BX-3004")] * 2
        for raw, score in [("BX-3884", .96), ("BX-3114", .92), ("BX-3888", .91)]:
            self.assertIsNone(_check_suffix(raw, score, data, iter([read("BX-3004")])))
        self.assertEqual(_check_suffix("BX-3884", .91, data, iter([read("BX-3004")])), "BX-3004")

    def test_decimal_requires_whole_row_and_both_isolated_reads(self):
        def check(value, *pair):
            return _signed_decimal(_NUMBER.fullmatch("-6125 mA"), iter(pair), [read("Load: "+value)])
        candidate = read("-61.25 mA")
        self.assertEqual(check("-61.25 mA", candidate, candidate), "-61.25 mA")
        self.assertIsNone(check("-6125 mA", candidate, candidate))
        self.assertIsNone(check("-61.25 mA", candidate))
        for bad in ("61.25 mA", "+61.25 mA", "-61.25 MA", "-6.125 mA", "-61.26 mA"):
            self.assertIsNone(check(bad, read(bad), read(bad)))

    def test_damaged_sign_requires_consensus(self):
        raw = "Load: • 56.71 mA"
        yes = read("Load: + 56.71 mA")
        self.assertEqual(_choice(raw, .91, [yes, yes], False), "Load: +56.71 mA")
        for bad in ("Load: -56.71 mA", "Load: +56.78 mA", "Load: +56.71 mV"):
            self.assertEqual(_choice(raw, .91, [read(bad)] * 2, False), raw)

    @unittest.skipUnless(find_spec("cv2") and find_spec("numpy"), "image extras")
    def test_no_value_crop_without_clear_gap(self):
        import numpy as np
        pixels = np.full((24, 120, 3), 255, dtype=np.uint8)
        pixels[4:20, 3:117] = 0
        with patch("adaptive_ocr.panel.recognize", return_value=read("A-12")) as fn:
            self.assertFalse(list(_isolated_reads(None, pixels, (0, 0, 60, 12))))
            fn.assert_not_called()
            pixels[:, 56:67] = 255
            self.assertEqual(len(list(_isolated_reads(None, pixels, (0, 0, 60, 12)))), 3)
            self.assertEqual(fn.call_count, 3)
