"""One portable app, two reader modes, and a separate offline text workflow."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"installer"))
from wizard import Session
from setup_core import Installation, VERSION
import worker


class ReaderSettings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        with patch("wizard.recommend", return_value="light"):
            self.s = Session(self.data)
        self.inst = self.s.install

    def ready(self, *keys):
        self.inst.state.mkdir(parents=True, exist_ok=True)
        for group in ("image", "tess"):
            self.inst.package_dir(group).mkdir(parents=True, exist_ok=True)
        for key in keys:
            (self.inst.state/(key+".json")).write_text(json.dumps(
                dict(engine=key, version=VERSION, models=str(self.data))), encoding="utf8")

    def configure(self, mode, keys, auto=True):
        return self.s.route("configure", dict(mode=mode, engines=keys, autoRead=auto))

    def test_first_launch_and_text_need_no_engine(self):
        with patch.object(self.inst,"worker",side_effect=AssertionError), \
                patch.object(self.inst,"install",side_effect=AssertionError):
            self.assertIsNone(self.s.status()["settings"])
            self.assertEqual(self.s.route("text",{"text":"The optional arqument is missing."})["text"],
                             "The optional argument is missing.")
            self.assertRaises(ValueError, self.inst.recognize, "auto", "a.png")
            self.assertFalse(self.inst.preferences.exists())

    def test_remember_fixed_reader_and_do_not_switch_on_failure(self):
        self.ready("windows","tess")
        state = self.configure("fixed",["windows"],False)
        self.assertEqual(state["ready"],["windows"])
        reopened = Installation(self.data)
        self.assertEqual(reopened.settings(),dict(mode="fixed",engines=["windows"],autoRead=False))
        for other in ("tess","auto"):
            self.assertRaises(ValueError,reopened.recognize,other,"a.png")
            self.assertRaises(ValueError,self.s.start,[other])
            self.assertRaises(ValueError,worker.main,"read",self.data,other,self.data,"a.png")
        with patch.object(reopened,"worker",side_effect=RuntimeError("failed")) as invoke:
            self.assertRaises(RuntimeError,reopened.recognize,"windows","a.png")
            invoke.assert_called_once()
        (reopened.state/"windows.json").unlink()
        self.assertEqual(reopened.ready_engines(),[])
        self.assertRaises(ValueError,reopened.recognize,"windows","a.png")

    def test_invalid_or_busy_change_keeps_previous_choice(self):
        self.ready("windows")
        choice = self.configure("fixed",["windows"])["settings"]
        for m,keys in (("fixed",[]),("fixed",["windows","tess"]),("auto",[]),
                       ("auto",["windows","windows"]),("auto",["auto"]),("other",["vl"])):
            self.assertRaises(ValueError,self.configure,m,keys)
        self.assertRaises(ValueError,self.configure,"fixed",["windows"],"true")
        self.s.busy=True
        self.assertRaises(ValueError,self.configure,"auto",["tess"])
        self.assertEqual(self.inst.settings(),choice)
        self.inst.preferences.write_text("null",encoding="utf8")
        self.assertTrue(self.s.status()["invalidSettings"])
        self.assertRaises(ValueError,self.inst.require_engine,"windows")

    def test_save_only_installs_missing_allowed_readers(self):
        self.ready("windows")
        with patch.object(self.s,"start") as start:
            self.configure("auto",["windows","tess"])
            start.assert_called_once_with(["tess"])
        self.assertRaises(ValueError,self.inst.require_engine,"glm")
        self.ready("tess")
        self.assertEqual(self.inst.ready_engines(),["windows","tess"])
        with patch.object(self.s,"start") as start:
            self.configure("fixed",["tess"])
            start.assert_not_called()
        self.assertEqual(self.inst.ready_engines(),["tess"])
        self.assertTrue(self.inst.is_ready("windows"))

    @unittest.skipUnless(all(find_spec(x) for x in ("cv2","PIL","numpy")), "Image dependencies")
    def test_auto_falls_back_within_saved_set_only(self):
        from adaptive_ocr import ImageResult
        import contextlib
        self.ready("windows","tess")
        self.configure("auto",["tess","windows"])
        calls=[]
        class Reader:
            def read(self, frame, *, mode):
                return ImageResult("Test reading here", "Test reading here", None, (), None, False)
        def open_one(inst,key):
            calls.append(key)
            if key=="tess":
                raise RuntimeError("Unavailable")
            return contextlib.nullcontext(Reader())
        with patch.object(worker,"open_reader",side_effect=open_one), \
                patch.object(Installation,"install",side_effect=AssertionError):
            result=worker.main("read",self.data,"auto",self.data,str(ROOT/"examples/first-page.png"))
        self.assertEqual(calls[:2],["tess","windows"])
        self.assertEqual(result["used"],["windows"])
        self.assertTrue(result["review"])
