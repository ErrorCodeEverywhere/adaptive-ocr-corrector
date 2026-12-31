"""Contracts for parallel Windows batches and conservative review."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys, unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'installer'),str(ROOT/'skills/ocr-context-corrector/scripts')]
from wizard import Session


class BatchLimits(unittest.TestCase):
    def test_text_is_serial_and_rejects_nonexistent_lane(self):
        with TemporaryDirectory() as folder:
            s=Session(Path(folder),discover=False)
            self.addCleanup(s.end_batch)
            opened=s.route("batch/open",dict(kind="text",pages=100,parallel=True))
            self.assertEqual(opened["lanes"],1)
            for invalid in [-1,1,True,"0"]:
                with self.assertRaises(ValueError):
                    s.route("batch/item",dict(token=opened["token"],data=b"Hello",extension=".txt",lane=invalid))
            row=s.route("batch/item",dict(token=opened["token"],data=b"Hello",extension=".txt"))
            self.assertEqual(row["final"],"Hello")
            s.end_batch()

class Consensus(unittest.TestCase):
    @staticmethod
    def sample(text,flags):
        return dict(text=text,raw=text,review=True,warnings=tuple(flags))

    def test_single_region_needs_matching_full_text_and_no_risk(self):
        from page_review import checked
        line="The office opens at 8:15 on Monday. Please arrive early."
        row=self.sample(line,["single-region"])
        self.assertFalse(checked(row,line)["review"])
        for other in [None, line.replace('Monday','Tuesday'), line.replace('8:15','8:16')]:
            self.assertTrue(checked(self.sample(line,["single-region"]),other)["review"])

    def test_agreement_never_clears_changed_or_critical_results(self):
        from page_review import checked
        for line,reason in [
            ("Leave the spare keys next to the main office.","check-underscore"),
            ("Check the ticket ID FO-218 in your email.","single-region"),
            ("Wait for 3S minutes with the main valve open.","single-region"),
            ("The last count was -0.2 mm at the end.","check-numeric-dash"),
            ("Take the next bus from the main station.","check-small-text")]:
            self.assertTrue(checked(self.sample(line,[reason]),line)["review"])
        line="The room is free from ten to eleven."
        row=self.sample(line,["single-region"])
        row["raw"]="The room is free from ten to eleyen."
        self.assertTrue(checked(row,line)["review"])

class Bounds(unittest.TestCase):
    def test_worker_limits_and_opt_out(self):
        from wizard import batch_width
        job=dict(engine="windows",kind="images",parallel=True,pages=60)
        self.assertEqual(batch_width(job,False,24),3)
        self.assertEqual(batch_width(job,False,6),2)
        self.assertEqual(batch_width(dict(job,pages=22),False,24),2)
        for other in (dict(job,pages=12),dict(job,parallel=False),dict(job,engine="auto"),
                      dict(job,engine="tess"),dict(job,pages="64"),dict(job,kind="text")):
            self.assertEqual(batch_width(other,False,24),1)
        self.assertEqual(batch_width(job,True,24),1)
        self.assertEqual(batch_width(job,False,4),1)

    def test_labels_require_a_third_exact_reading(self):
        from page_review import checked
        from types import SimpleNamespace
        from importlib.util import find_spec
        if not find_spec('cv2') or not find_spec('numpy'):
            self.skipTest('requires image extras')
        import numpy as np
        text="The station used unit XY7 for the entire test."
        frame=np.zeros((25,120,3),dtype=np.uint8)
        for extra, expected in [(text,False),(text.replace("7","1"),True),("",True)]:
            def read_lines(view):
                self.assertEqual(view.shape,(100,480,3))
                return [SimpleNamespace(text=extra)]
            reader=SimpleNamespace(engine=SimpleNamespace(read_lines=read_lines))
            result=checked(Consensus.sample(text,["single-region"]),text,reader=reader,frame=frame)
            self.assertEqual(result['review'],expected)
            self.assertEqual(result['text'],text)
            self.assertEqual(result['raw'],text)

    def test_split_alphanumeric_code_is_not_a_layout_only_warning(self):
        from page_review import checked
        for code in ("AB 736","42 ZX","Y 302","CZ - 81"):
            text=f"Read the value from unit {code} and close the panel."
            result=checked(Consensus.sample(text,["single-region"]),text)
            self.assertTrue(result["review"], code)
