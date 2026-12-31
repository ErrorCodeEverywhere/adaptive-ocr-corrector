"""Guard short, ambiguous labels and valid IDs in the PP-OCRv5 preview."""
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr.panel import (
    _choice, _duplicate_unit, _missing_key, _needs_confirmation, _proposed_key, _targets,
    _split_observed, unmarked_pair,
)


def crop(text, score=.99):
    return {"rec_text": text, "rec_score": score}


class PanelLabels(unittest.TestCase):
    def test_split_only_after_matching_complete_reads(self):
        raw, full = "ParDKM-523", "Part ID: KM-523"
        self.assertEqual(_split_observed(raw, [crop(full)] * 2), full)
        for other in ("Part ID: KM-528", "Part ID: K-523", "Part ID: M-523", "KM-523"):
            self.assertIsNone(_split_observed(raw, [crop(full), crop(other)]))
        self.assertIsNone(_split_observed(raw, [crop(full, .90), crop(full)]))
        self.assertIsNone(_split_observed("OtherKM-523", [crop(full)] * 2))

    def test_keep_full_label_over_truncated_word(self):
        result = _choice("ProbeID:HC-921", .93, [crop("ProD: HC-921")] * 2, True)
        self.assertEqual(result, "Probe ID: HC-921")

    def test_complete_key_needs_two_observed_matches(self):
        raw = "ProD: QF-397"
        full = "Probe ID: QF-397"
        for source in (raw, "Prob ID:QF-397", "Pro: QF-397"):
            self.assertEqual(_choice(source, .88, [crop(full)] * 2, True), full)
        self.assertEqual(_choice(raw, .88, [crop(raw), crop(full)], True), raw)
        self.assertEqual(_choice(raw, .88, [crop(full, .92)] * 2, True), raw)

    def test_no_simultaneous_reconstruction(self):
        self.assertIsNone(_proposed_key("ProD: QF-397", "Probe ID: QF-391"))
        self.assertFalse(_missing_key("Serial", "Serial ID"))
        self.assertFalse(_missing_key("Prx", "Probe ID"))
        self.assertFalse(_missing_key("Pr", "Probe ID"))
        self.assertFalse(_missing_key("ID", "Item ID"))

    def test_dropped_letter_requires_same_digits_and_weak_source(self):
        raw, full = "Lot: M-430", "Lot: MX-430"
        self.assertEqual(_choice(raw, .92, [crop(full)] * 2, True), full)
        self.assertEqual(_choice(raw, .98, [crop(full)] * 2, True), raw)
        self.assertEqual(_choice(raw, .92, [crop("Lot: MX-438")] * 2, True), raw)
        self.assertEqual(_choice(raw, .92, [crop(full, .96)] * 2, True), raw)

    def test_keep_numeric_id(self):
        raw = "Part ID: 0-993"
        self.assertEqual(_choice(raw, .89, [crop("Part ID: O-993")] * 2, True), raw)

    def test_only_plausible_disputes_need_another_crop(self):
        raw = "Part ID: GT-3201"
        changed = crop("Part ID: CT-3201")
        self.assertTrue(_needs_confirmation(raw, changed, changed))
        self.assertFalse(_needs_confirmation(raw, crop(raw), changed))
        self.assertFalse(_needs_confirmation(raw, crop(raw), crop(raw)))
        self.assertFalse(_needs_confirmation(raw, changed, crop("Part ID: CX-3501")))

    def test_ignore_only_trailing_counter(self):
        def targets(*lines):
            return _targets([SimpleNamespace(text=x) for x in lines])
        data = ("Part ID: T0-342", "Depth: 14.2 m")
        self.assertEqual(targets(*data, "Shelf 12"), (0, 1))
        self.assertIsNone(targets(*data, "Shelfc 12"))
        self.assertIsNone(targets("Shelf 12", *data))
        self.assertIsNone(targets(*data, "Step: 3.40 m"))

    def test_missing_colon_and_single_missing_letter(self):
        raw, clean = "Probe D ZQ-1234", "Probe ID: ZQ-1234"
        self.assertEqual(_choice(raw, .91, [crop(clean, .92), crop(clean)], True), clean)
        # Similar labels also qualify for the pre-existing .90 agreement rule.
        self.assertEqual(_choice(raw, .91, [crop(clean, .89)] * 2, True), raw)
        short = "Pro ZQ-1234"
        self.assertEqual(_choice(short, .91, [crop(clean, .92)] * 2, True), short)
        self.assertEqual(_choice(short, .91, [crop(clean, .92), crop(clean)], True), clean)

    def test_delimiter_free_pair_needs_measurement_evidence(self):
        def pair(*values):
            return unmarked_pair([SimpleNamespace(text=line) for line in values])
        self.assertTrue(pair("Part ID AM-980", "Depth -1.25 m"))
        self.assertFalse(pair("Part ID AM-980", "Depth -1.25 MXZ"))
        self.assertFalse(pair("Part ID AM-980", "Depth -1.25 m", "Flow 2.31 m"))
        self.assertFalse(pair("Part ID AM-980", "Depth -1.25 m", "Price\tQty"))

    def test_meter_is_not_automatically_a_millimeter(self):
        raw, full = "Depth: -1.50 m", "Depth: -1.50 mm"
        self.assertEqual(_choice(raw, .91, [crop(full)] * 2, False), raw)
        self.assertEqual(_choice(raw, .91, [crop(full)] * 2, False, repeated=True), full)
        for alt in ("Depth: 1.50 mm", "Depth: -1.51 mm"):
            self.assertEqual(_choice(raw, .91, [crop(alt)] * 2, False, repeated=True), raw)
        self.assertEqual(_choice(raw, .91, [crop(full, .95)] * 2, False, repeated=True), raw)

    @unittest.skipUnless(find_spec("numpy"), "Requires image extras")
    def test_unit_shape_requires_two_repeated_glyphs(self):
        import numpy as np
        pixels = np.full((12, 40, 3), 255, dtype=np.uint8)
        box = (0, 0, 20, 6)
        self.assertFalse(_duplicate_unit(pixels, box))
        pixels[1:11, 1:4] = 0
        for start in (12, 22):
            pixels[1:11, start:start+9:4] = 0
            pixels[1:3, start:start+9] = 0
            self.assertEqual(_duplicate_unit(pixels, box), start == 22)
