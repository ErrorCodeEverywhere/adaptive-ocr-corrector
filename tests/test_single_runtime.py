"""Standalone signed executable layout, legacy compatibility and offline launch."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, ImageResult, image_cli
from adaptive_ocr.vision_server import _launch_prefix, WEIGHTS
from adaptive_ocr.setup_check import local_paths, setup_report


class RuntimeTests(unittest.TestCase):
    def test_command_prefix(self):
        for name in ("llama-server", "llama-server.exe"):
            self.assertEqual(_launch_prefix(Path(name)), [name])
        self.assertEqual(_launch_prefix(Path("LLAMA.EXE")), ["LLAMA.EXE", "serve"])

    @unittest.skipUnless(os.name == "nt", "Windows local directory discovery")
    def test_discovery_and_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp).resolve()
            (folder/"bin").mkdir()
            single=folder/"bin"/"llama.exe"
            single.touch()
            self.assertEqual(local_paths(folder), (single,folder/"models"))
            legacy=single.with_name("llama-server.exe")
            legacy.touch()
            self.assertEqual(local_paths(folder)[0],legacy)

    def test_offline_spawn_and_rejection(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen") as spawn, \
                patch("adaptive_ocr.vision_server.socket.socket") as sock, \
                patch("adaptive_ocr.vision_server._ready", return_value=True):
            directory=Path(tmp).resolve()
            exe=directory/"llama.exe"
            exe.touch()
            for name in WEIGHTS["glm-ocr"]:
                (directory/name).write_bytes(b"GGUF")
            sock.return_value.__enter__.return_value.getsockname.return_value=("127.0.0.1",12345)
            runtime=spawn.return_value
            runtime.poll.return_value=None
            with OCR.from_gguf("glm-ocr", server=exe,model_dir=directory):
                cmd=spawn.call_args.args[0]
                self.assertEqual(cmd[:3],[str(exe),"serve","-m"])
                self.assertIn("--offline",cmd)
                self.assertIn("--no-webui",cmd)
                self.assertNotIn("--api-key",cmd)
                self.assertTrue(spawn.call_args.kwargs["env"]["LLAMA_API_KEY"])
                self.assertEqual(cmd[cmd.index("--host")+1],"127.0.0.1")
            runtime.terminate.assert_called_once()
            for code in (0xC0E90002,-1058471934):
                runtime.poll.return_value=runtime.returncode=code
                with self.assertRaisesRegex(RuntimeError,"Keep Windows protection enabled"):
                    with OCR.from_gguf("glm-ocr",server=exe,model_dir=directory):
                        self.fail("blocked launch must not continue")
            unknown=directory/"unrelated.exe"
            unknown.touch()
            with self.assertRaises(ValueError):
                with OCR.from_gguf("glm-ocr",server=unknown,model_dir=directory):
                    self.fail("unexpected executable name")

    def test_availability_does_not_launch(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen") as spawn:
            d=Path(tmp)
            exe=d/"llama.exe"
            exe.touch(mode=0o755)
            for name in WEIGHTS["glm-ocr"]:
                (d/name).write_bytes(b"GGUF")
            lines,_=setup_report(server=exe,model_dir=d,profiles=["glm-ocr"])
            self.assertTrue(any("llama.exe found" in s for s in lines))
            spawn.assert_not_called()


@unittest.skipUnless(all(find_spec(x) for x in ("cv2","PIL","numpy")), "Image dependencies")
class FixedEnginePageTests(unittest.TestCase):
    def test_page_with_individual_model(self):
        from PIL import Image
        class Reader:
            def read(self,image,*,mode):
                return ImageResult("Plain printed text here","Plain printed text here",None,(),None,False)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"sample.png"
            im=Image.new("RGB",(150,90),"white")
            im.paste("black",(12,10,130,21))
            im.save(file)
            for engine in ("glm-ocr","qwen3-vl","paddleocr-vl","paddle"):
                buf=io.TextIOWrapper(io.BytesIO(),encoding="utf8")
                args=["image",str(file),"--engine",engine,"--page","--smart"]
                if engine=="paddle":
                    args.extend(["--detector","d","--reader","r"])
                with patch.object(image_cli,"_reader",return_value=contextlib.nullcontext(Reader())), \
                        patch.object(sys,"argv",args),contextlib.redirect_stdout(buf):
                    image_cli.main()
                data=json.loads(buf.buffer.getvalue())
                self.assertEqual(data["regions"][0]["result"]["primary"],engine)
