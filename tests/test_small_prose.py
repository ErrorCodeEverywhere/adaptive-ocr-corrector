from pathlib import Path
import sys,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/ocr-context-corrector/scripts'))
from adaptive_ocr.page_review import select_prose

class SmallProse(unittest.TestCase):
    def test_visible_missing_line_and_protected_measurement(self):
        a="The instrument rea& 1.8 V."
        b="Check the reference before starting.\nThe instrument reads 7.8 V."
        self.assertEqual(select_prose(a,b,bands=2),"Check the reference before starting.\n"+a)
        self.assertEqual(select_prose(a,b,bands=1),a)

    def test_recover_clipped_sentence_but_keep_the_unchanged_row(self):
        a="the road before\nOrder code C31, value 6.21 mV."
        b="Check the road before leaving.\nOrder code C81, value 6.27 mV."
        self.assertEqual(select_prose(a,b,bands=2),"Check the road before leaving.\nOrder code C31, value 6.21 mV.")

    def test_clean_words_numbers_and_structured_fields_are_not_votes(self):
        for a,b in [
          ("The clerk left the counter.","The clerk left the country."),
          ("Order BX-19: pay $8.20.","Order BX-19: pay $8.29."),
          ("The unit repor&s 0.50 mW.","The unit reports 0.50 MW."),
          ("Print the bill today.","Pay the bill today."),
          ("Stop the pump after use.","Do not stop the pump after use."),
          ("Sensor\tcode\t117","Sensor code 777"),
          ("Click the button now.","Unrelated words from another page."),
          ("The last desk is free.","The last desk is free.\nUse probe Z91 at 55 V.")]:
            self.assertEqual(select_prose(a,b,bands=len(b.splitlines())),a)

    def test_only_the_wording_seen_in_the_second_pass_is_available(self):
        a="Use the clean water before startÜng."
        b="Use the clean water before starting."
        self.assertEqual(select_prose(a,b,bands=1),b)
        self.assertEqual(select_prose(a,b,bands=3),a)

    def test_alignment_with_stable_id_and_missing_word(self):
        cases=[
          ("The operator opened the before lunch.","The operator opened the file before lunch."),
          ("The unit Z-735 was retÜmed during the aftemoon.","The unit Z-735 was returned during the afternoon."),
        ]
        for first,second in cases:
            self.assertEqual(select_prose(first,second,bands=1),second)

    def test_repeated_word_and_unit_or_negation_change_are_not_recoveries(self):
        for first,alt in [
          ("Please reset the red button.","Please reset the red red button."),
          ("Wait for 35 ms before startÜng.","Wait for 35 s before starting."),
          ("The original order was n0t completed.","The original order was completed."),
          ("Hold the fiIter in place until morning.","Hold the filter in place until morning!"),
          ("The device must not be rernoved.","The device must be removed.")]:
            self.assertEqual(select_prose(first,alt,bands=1),first)

    def test_short_fragment_needs_three_distinct_words_in_order(self):
        a="the valve test"
        b="Start the valve after the pressure test."
        self.assertEqual(select_prose(a,b,bands=1),b)
        self.assertEqual(select_prose("valve test",b,bands=1),"valve test")
        self.assertEqual(select_prose("test the valve",b,bands=1),"test the valve")

    def test_missing_row_cannot_create_a_number_or_numbered_label(self):
        a="Channel A is ready."
        for lead in ("Voltage 3.14 V today.", "PLANT ID was accepted.", "E17 is the new serial."):
            self.assertEqual(select_prose(a,lead+"\n"+a,bands=2),a)

    def test_no_omitted_words_or_lost_units_from_damaged_readings(self):
        for before,after in [
            ("Inspect the door before assembly,","Inspect the door assembly."),
            ("Use the offset •0.491 mrn from the last inspection.","Use the offset •0.491 from the last inspection."),
            ("Test at ~3.51 mA while wairing.","Test at ~3.51 MA while waiting."),
        ]:
            self.assertEqual(select_prose(before,after,bands=1),before)
