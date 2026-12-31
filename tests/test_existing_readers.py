"""Discovery is read-only. Reuse keeps the saved choice and never downloads."""
from pathlib import Path
from importlib.util import find_spec
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"installer"))
sys.path.insert(0, str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR
from adaptive_ocr.native_tesseract import parse_tsv
import assets
import discovery
from setup_core import Installation, VERSION
from wizard import Session

HEADER = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"


class ExistingReaders(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.data = self.base/"new"
        self.data.mkdir()
        self.old = self.base/"Adaptive-OCR-old/local-data"
        self.inst = Installation(self.data)
        self.legacy = Installation(self.old)

    def write(self, file, data=b""):
        file.parent.mkdir(exist_ok=True,parents=True)
        file.write_bytes(data)
        return file

    def candidates(self):
        with patch("discovery.windows_english",return_value=False), \
                patch("discovery.find_native",return_value=None), \
                patch("discovery.find_paddle",return_value=None), \
                patch("discovery.data_roots",return_value=[self.old]), \
                patch("subprocess.run",side_effect=AssertionError):
            return discovery.scan(self.inst, self.data, VERSION)

    def test_nearby_state_and_preferences_are_read_only(self):
        self.legacy.save_settings("fixed",["tess"],False)
        package=self.legacy.package_dir("tess")
        self.write(package/"node.exe",b"node")
        self.write(package/"node_modules/tesseract.js/package.json",b"{}")
        record=self.write(self.legacy.state/"tess.json",json.dumps(
            dict(engine="tess",version=VERSION,models=str(self.old/"models"))).encode())
        self.assertIn(self.old,list(discovery.data_roots(self.base/"Adaptive-OCR-new",self.data,{})))
        before=assets.digest(record)
        candidates, previous=self.candidates()
        self.assertEqual(list(candidates),["tess"])
        self.assertEqual(previous,dict(mode="fixed",engines=["tess"],autoRead=False))
        self.assertEqual(before,assets.digest(record))
        self.assertEqual(list(self.data.iterdir()),[])
        record.write_text('{"engine":"tess","version":"old"}',encoding="utf8")
        self.assertEqual(self.candidates(),({},None))

    def test_missing_external_files_do_not_trigger_replacement(self):
        self.inst.save_settings("fixed",["tess"],True)
        self.inst.package_dir("image").mkdir(parents=True)
        self.write(self.inst.state/"tess.json",json.dumps(dict(engine="tess",version=VERSION,
            models=str(self.data),source=dict(kind="portable",path=str(self.old)))).encode())
        self.assertFalse(self.inst.is_ready("tess"))
        self.assertEqual(self.inst.estimate(["tess"]),0)
        with patch.object(self.inst,"worker",side_effect=AssertionError), \
                patch("setup_core.cached",side_effect=AssertionError):
            self.assertRaises(ValueError,self.inst.recognize,"tess","missing.png")

    def test_native_detection_and_hash_change(self):
        exe=self.write(self.base/"Local Tools/tesseract.exe",b"sample")
        lang=self.base/"lang"
        with patch("discovery._registry_dirs",return_value=[]),patch("subprocess.run",side_effect=AssertionError):
            cfg=discovery.find_native({"PATH":str(exe.parent),"TESSDATA_PREFIX":str(lang)})
            self.assertEqual(cfg["path"],str(exe.resolve()))
            self.assertEqual(cfg["tessdata"],str(lang))
            self.assertIsNone(discovery.find_native({"PATH":"./unknown"}))
        self.inst.package_dir("image").mkdir(parents=True)
        self.write(self.inst.state/"native.json",json.dumps(dict(engine="native",version=VERSION,
            models=str(self.data),source=cfg)).encode())
        self.assertTrue(self.inst.is_ready("native"))
        self.inst.sources["native"]=dict(cfg,sha256="changed")
        self.assertFalse(self.inst.is_ready("native"))
        self.assertEqual(self.inst.source("native")["sha256"],"changed")

    def test_reuse_only_rejects_unavailable_before_settings_write(self):
        with patch("wizard.recommend",return_value="light"):
            s=Session(self.data, discover=False)
        with patch.object(s,"start",side_effect=AssertionError):
            self.assertRaises(ValueError,s.route,"configure",
                              dict(mode="fixed",engines=["paddle"],autoRead=True,reuseOnly=True))
        self.assertFalse(s.install.preferences.exists())

    def test_foreign_config_cannot_supply_an_interpreter(self):
        exe=self.write(self.old/"malicious/python.exe",b"sample")
        self.write(self.legacy.state/"paddle.json",json.dumps(dict(engine="paddle",version=VERSION,
             source=dict(kind="python",path=str(exe),models=str(self.old),sha256=assets.digest(exe)))).encode())
        with patch.dict(assets.LOCK["models"],{"paddle":{}}):
            self.assertEqual(self.candidates(),({},None))

    def test_paddle_venv_requires_modules_and_models(self):
        venv=self.base/"active"
        env={"VIRTUAL_ENV":str(venv)}
        self.write(venv/"pyvenv.cfg")
        self.write(venv/"Scripts/python.exe")
        for name in ("paddle","paddleocr","numpy","cv2"):
            self.write(venv/"Lib/site-packages"/name/"__init__.py")
        self.write(venv/"Lib/site-packages/paddleocr-3.8.0.dist-info/METADATA")
        with patch.dict(assets.LOCK["models"],{"paddle":{"example/data":{"size":3}}}):
            self.assertIsNone(discovery.find_paddle(env,self.data))
            self.write(self.data/"example/data",b"abc")
            self.assertEqual(discovery.find_paddle(env,self.data)["kind"],"python")

    def test_fingerprint_detects_modified_or_extra_files(self):
        f=self.write(self.old/"paddle/module.py",b"old")
        expected=assets.tree_digest(self.old)
        f.write_bytes(b"new")
        self.assertNotEqual(assets.tree_digest(self.old),expected)
        f.write_bytes(b"old")
        self.write(self.old/"extra.py")
        self.assertNotEqual(assets.tree_digest(self.old),expected)

    def test_tsv_order_and_confidence(self):
        data=HEADER+"5\t1\t1\t1\t1\t1\t2\t3\t4\t8\t95\tOne\n5\t1\t1\t1\t1\t2\t8\t4\t5\t9\t80\tword\n"
        lines=parse_tsv(data)
        self.assertEqual((lines[0].text,lines[0].box,lines[0].score),("One word",(2,3,13,13),.8))
        self.assertRaises(ValueError,parse_tsv,"wrong header")
        self.assertRaises(ValueError,parse_tsv,HEADER+"5\t1\t1")
        self.assertRaises(ValueError,parse_tsv,data.replace("\t95\t","\tnan\t"))

    @unittest.skipUnless(find_spec("cv2") and find_spec("numpy"), "optional image dependencies")
    def test_native_adapter_uses_original_binary_and_stdin(self):
        import numpy as np
        exe=self.write(self.base/"Local Tools/tesseract.exe")
        engine=OCR.tesseract(exe,language="eng+deu")
        with patch("subprocess.run") as run:
            run.return_value.returncode=0
            run.return_value.stdout=(HEADER+"5\t1\t1\t1\t1\t1\t2\t4\t5\t6\t92\tHello\n").encode()
            r=engine.read(np.zeros((32,64,3),dtype=np.uint8),mode="direct")
        self.assertEqual(r.raw,"Hello")
        self.assertEqual(run.call_args.args[0][:5],[str(exe),"stdin","stdout","-l","eng+deu"])
        self.assertTrue(run.call_args.kwargs["input"].startswith(b"\x89PNG"))
        self.assertFalse(run.call_args.kwargs.get("shell"))
        self.assertRaises(ValueError,OCR.tesseract,exe,language="--help")
