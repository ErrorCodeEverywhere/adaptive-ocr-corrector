"""Desktop review should warn without rewriting customer IDs, measurements or known words."""
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'installer'),str(ROOT/'skills/ocr-context-corrector/scripts')]
from page_review import assess

class ReviewTests(unittest.TestCase):
    def test_second_view_must_not_duplicate_a_split_prefix(self):
        text="The col lection is due on Friday."
        other="The col collection is due on Friday."
        revised,flags=assess(text,other)
        self.assertEqual(revised,text)
        self.assertIn("verify-views",flags)

    def test_flag_suspect_values_but_preserve_evidence(self):
        for s in ("Lot G0-192", "Mass 4.25 mg", "Wait 4S minutes", "Total $28.00", "At 8:3Ø am"):
            with self.subTest(s=s):
                value, flags = assess(s)
                self.assertEqual(value,s)
                self.assertTrue(flags)
        self.assertEqual(assess("We arrived in the morning."),("We arrived in the morning.",()))

    def test_two_views_protect_codes_and_only_promote_supported_spelling(self):
        text="Your parcel was retumed on time."
        clear="Your parcel was returned on time."
        self.assertEqual(assess(text,clear)[0],clear)
        self.assertTrue(assess(text,clear)[1])
        for original,other in (("Record B17 at 3.5 V","Record 817 at 3.6 V"),
                               ("Check the port.","Check the post."),
                               ("Total 1,230.50","Total 1230.50")):
            self.assertEqual(assess(original,other)[0],original)
            self.assertIn("verify-views",assess(original,other)[1])

    def test_agreement_reduces_routine_reminders_without_hiding_ambiguous_ids(self):
        plain="The current price is $12.50."
        self.assertEqual(assess(plain,plain),(plain,()))
        risky="Check order AO-419 now."
        self.assertIn("verify-values",assess(risky,risky)[1])
        self.assertEqual(assess("Keep this label.","Keep this lahel."),("Keep this label.",()))

    def test_preview_repairs_sentence_end_but_not_a_trailing_identifier(self):
        first="The device is ready-\nKeep the ID A77-"
        second="The device is ready.\nKeep the ID A77."
        self.assertEqual(assess(first,second)[0],"The device is ready.\nKeep the ID A77-")

    def test_unfinished_sentence_and_unusual_initial_word_deserve_another_view(self):
        s="First part is complete.\nReview the attached documents"
        self.assertEqual(assess(s,s+".")[0],s+".")
        s="Please enter the room.\nTkae your seat."
        self.assertIn("verify-views",assess(s,"Please enter the room.\nTake your seat.")[1])
