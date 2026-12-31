"""Confirmed processing comparisons are distinct from spelling feedback."""
from importlib.util import find_spec
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"installer"))
sys.path.insert(0,str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, OCRLine, Pipeline, ProcessingHistory
from adaptive_ocr.processing import image_profile
from setup_core import Installation, processing_history
from wizard import Session
import worker

IMAGE = ROOT/"examples/first-page.png"
REF = "The library opens at nine every morning."
IMAGES = all(find_spec(name) for name in ("cv2","numpy","PIL"))


class History(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.db = self.data/"processing.sqlite3"
        self.h = processing_history(self.data, "demo", "windows")

    def record(self, i, baseline="bad", direct="bad", prepared=REF, ref=REF):
        return self.h._record("19+", str(i), baseline, direct, prepared, ref)

    def choose(self):
        with patch("adaptive_ocr.processing.image_profile", return_value="19+"):
            return self.h.choose(IMAGE)

    def test_no_implicit_write_or_implicit_learning(self):
        self.assertEqual(self.h.snapshot()["records"],[])
        self.assertEqual(self.choose().method,"default")
        self.assertRaises(ValueError,self.record,1,ref="too short")
        self.assertFalse(self.db.exists())

    def test_wins_pause_restart_undo_and_no_plaintext(self):
        self.record(1)
        self.record(2)
        self.assertEqual(self.choose().method,"default")
        key = self.record(3)
        self.h = processing_history(self.data,"demo","windows")
        self.assertEqual((self.choose().method,self.choose().wins),("prepared",3))
        self.assertNotIn(REF.encode(), self.db.read_bytes())
        self.h.pause()
        self.assertEqual(self.choose().reason, "paused")
        self.assertRaises(ValueError,self.record,4)
        self.h.pause(False)
        self.assertEqual(self.choose().method,"prepared")
        self.h.retract(key)
        self.assertEqual(self.choose().method,"default")
        self.assertRaises(ValueError,self.h.retract,key)

    def test_reader_project_mode_and_height_isolation(self):
        for i in range(3):
            key = self.record(i)
        for other in (processing_history(self.data,"different","windows"),
                      processing_history(self.data,"demo","native"),
                      ProcessingHistory(self.db,project="demo",reader="windows-page-v1",mode="pad")):
            self.assertFalse(other.snapshot()["records"])
            self.assertRaises(ValueError,other.retract,key)
        with patch("adaptive_ocr.processing.image_profile",return_value="1-9"):
            self.assertEqual(self.h.choose(IMAGE).examples,0)

    def test_one_loss_blocks_a_winner(self):
        for i in range(3):
            self.record(i,direct=REF,prepared="bad")
        self.assertEqual(self.choose().method,"direct")
        bad = self.record(4,baseline=REF,prepared="bad")
        self.assertEqual(self.choose().method,"default")
        self.h.retract(bad)
        self.assertEqual(self.choose().method,"direct")

    def test_ties_and_small_effects_keep_default(self):
        for i in range(3):
            self.record(i,direct=REF)
        self.assertEqual(self.choose().reason,"tie")
        self.h = processing_history(self.data, "another", "windows")
        for i in range(3):
            self.record(i,baseline="x"*300+"y",prepared="x"*300,ref="x"*300)
        self.assertEqual(self.choose().method,"default")

    def test_stale_comparison_wrong_scope_and_replay(self):
        with patch("wizard.recommend", return_value="light"):
            session = Session(self.data,discover=False)
        session.comparison = ("token","demo","windows",dict(profile="19+",fingerprint="id"))
        session.result = dict(text="bad",pair=dict(direct="bad",prepared=REF))
        confirm = dict(id="token",project="demo",reader="windows",reference=REF,baseline=REF)
        for diff in (dict(id="stale"),dict(reader="native"),dict(project="other")):
            self.assertRaises(ValueError,session.route,"processing/confirm",{**confirm,**diff})
        self.assertFalse(self.db.exists())
        row = session.route("processing/confirm",confirm)["records"][0]
        self.assertGreater(row["baseline"],0)
        self.assertEqual(row["prepared"],0)
        self.assertRaises(ValueError,session.route,"processing/confirm",confirm)
        self.assertFalse((self.data/"learning.sqlite3").exists())
        self.assertRaises(ValueError,session.start,["auto"],b"png",compare=True)

    def test_unavailable_storage_preserves_default(self):
        self.db.write_bytes(b"invalid"*64)
        self.assertEqual(self.choose().reason,"unavailable")
        self.assertEqual(self.db.read_bytes(),b"invalid"*64)

    @unittest.skipUnless(IMAGES,"Image extras")
    def test_identical_pixels_count_once_and_blank_is_excluded(self):
        import numpy as np
        from PIL import Image
        opts = dict(baseline="bad",direct="bad",prepared=REF,reference=REF)
        self.h.confirm(IMAGE,**opts)
        with Image.open(IMAGE) as im:
            self.assertRaises(ValueError,self.h.confirm,im,**opts)
        self.assertEqual(len(self.h.snapshot()["records"]),1)
        self.assertIsNone(image_profile(np.full((100,100,3),255,np.uint8)))

    @unittest.skipUnless(IMAGES,"Image extras")
    def test_single_existing_callback_called_once_and_pipeline_preserved(self):
        for i in range(3):
            self.record(i)
        calls=[]
        pipe = Pipeline(lambda x: calls.append(x.shape) or REF)
        out, decision = self.h.run(pipe, IMAGE)
        self.assertEqual(out.text,REF)
        self.assertEqual(decision.method,"prepared")
        self.assertEqual(calls,[(472,1924,3)])
        self.assertEqual(pipe.preprocessing,"auto")
        self.assertRaises(ValueError,self.h.run,Pipeline(pipe.engine,preprocessing=False), IMAGE)

    @unittest.skipUnless(IMAGES,"Image extras")
    def test_desktop_fixed_reader_and_failure_recovery(self):
        inst = Installation(self.data)
        inst.save_settings("fixed",["windows"],True)
        for i in range(3):
            self.record(i)
        class Reader:
            def read_lines(self, pixels):
                return [OCRLine(REF,(0,0,400,30),.99)]
        with patch("worker.open_reader",side_effect=lambda *args:OCR(Reader())) as opened:
            result = worker.main("read",self.data,"windows",dict(processing_project="demo"),str(IMAGE))
            self.assertEqual(result["processing"]["method"],"prepared")
            self.assertEqual(result["used"],["windows"])
            self.assertEqual(opened.call_count,1)
        with patch("worker.open_reader",side_effect=[RuntimeError("unavailable"),OCR(Reader())]) as opened:
            result = worker.main("read",self.data,"windows",dict(processing_project="demo"),str(IMAGE))
            self.assertEqual(result["processing"]["reason"],"fallback")
            self.assertTrue(all(call.args[1]=="windows" for call in opened.call_args_list))
