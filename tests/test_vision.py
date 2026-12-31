"""Local vision contracts. No real model or network access required."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, ImagePlan, VisionResult, image_cli
from adaptive_ocr.vision import LocalVision, PROMPTS, _choose, _decode
from adaptive_ocr.vision_server import WEIGHTS


class ProtocolTests(unittest.TestCase):
    def test_supported_models(self):
        self.assertEqual(set(WEIGHTS), set(PROMPTS))
        self.assertEqual(set(PROMPTS), {"glm-ocr", "qwen3-vl", "paddleocr-vl"})

    def test_server_limits(self):
        for port in (-4, True, 0, "localhost", 65536):
            with self.assertRaises(ValueError):
                OCR.vision("glm-ocr", port=port)
        for args in (dict(timeout=0), dict(timeout=float("nan")), dict(timeout=False),
                     dict(max_tokens=0), dict(max_tokens=True), dict(max_tokens=8193),
                     dict(api_key="two\nlines"), dict(api_key="")):
            with self.assertRaises(ValueError):
                OCR.vision("qwen3-vl", port=8080, **args)
        with self.assertRaises(ValueError):
            OCR.vision("other", port=8080)
        with self.assertRaises(ValueError):
            OCR(LocalVision("glm-ocr",8080), recognizer=Mock())

    def test_bad_payloads(self):
        blank = {"message": {"content": ""}, "finish_reason": "stop"}
        self.assertEqual(_decode(json.dumps({"choices":[blank]})), ("","stop"))
        for response in ("", "null", "[]", "{}", '{"choices":[]}',
                         json.dumps({"choices":[blank,blank]}),
                         json.dumps({"choices":[dict(blank, message={"content":None})]})):
            with self.assertRaises(ValueError):
                _decode(response)

    def test_fallback_at_size_limit(self):
        r = ImagePlan("auto","pad_review","tight-edge",12,1,32,(3000,2000))
        for engine in ("qwen3-vl","glm-ocr"):
            plan = _choose(r,engine)
            self.assertEqual((plan.scale,plan.padding,plan.reason),(1,0,"vision-size-limit"))

    def test_cli_rejects_conflicting_engines(self):
        for opts in (["--engine","glm-ocr"], ["--engine","windows","--port","8"],
                     ["--engine","qwen3-vl","--server","x"],
                     ["--engine","paddleocr-vl","--port","1","--reader","x"],
                     ["--engine","glm-ocr","--port","1","--model-dir","x","--server","x"]):
            with patch.object(sys,"argv",["image",__file__,*opts]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                image_cli.main()
            self.assertEqual(caught.exception.code,2)

    def _pair(self, folder):
        exe = folder/"llama-server"
        exe.touch()
        for f in WEIGHTS["glm-ocr"]:
            (folder/f).write_bytes(b"GGUF")
        return exe

    def test_local_file_checks_before_start(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen") as start:
            folder = Path(tmp)
            exe = self._pair(folder)
            (folder/WEIGHTS["glm-ocr"][0]).write_bytes(b"bad!")
            for path in (exe,folder/"missing"):
                with self.assertRaises(ValueError), OCR.from_gguf("glm-ocr",server=path,model_dir=tmp):
                    pass
            start.assert_not_called()

    def test_managed_lifetime(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen") as start, \
                patch("adaptive_ocr.vision_server.socket.socket") as sock, \
                patch("adaptive_ocr.vision_server._ready",return_value=True):
            proc = start.return_value
            proc.poll.return_value = None
            sock.return_value.__enter__.return_value.getsockname.return_value=("127.0.0.1",12345)
            exe = self._pair(Path(tmp))
            with self.assertRaisesRegex(RuntimeError,"app error"):
                with OCR.from_gguf("glm-ocr",server=exe,model_dir=tmp) as reader:
                    self.assertEqual(reader.engine.port,12345)
                    cmd=start.call_args.args[0]
                    self.assertIn("--offline",cmd)
                    self.assertNotIn("--api-key",cmd)
                    self.assertEqual(cmd[cmd.index("--host")+1],"127.0.0.1")
                    raise RuntimeError("app error")
            proc.terminate.assert_called_once()
            proc.wait.assert_called_once()


@unittest.skipUnless(all(find_spec(x) for x in ("numpy","PIL","cv2")), "Optional image dependencies")
class ImageTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame=np.full((46,178,3),255,dtype=np.uint8)
        self.frame[1:9,1:173]=0
        self.frame[21:29,1:175]=0

    def test_preparation_and_direct_override(self):
        for name in PROMPTS:
            reader = OCR.vision(name,port=8111)
            with patch.object(reader.engine,"_generate",return_value=("English example","stop")) as call:
                x = reader.read(self.frame)
                self.assertIsInstance(x,VisionResult)
                self.assertEqual(x.lines,())
                self.assertIsNone(x.layout)
                self.assertEqual(x.engine,name)
                shape = (46,178,3) if name=="paddleocr-vl" else (156,420,3)
                self.assertEqual(call.call_args.args[0].shape,shape)
                y = reader.read(self.frame,mode="direct")
                self.assertEqual(call.call_args.args[0].shape,self.frame.shape)
                self.assertEqual(y.raw,y.text)
                self.assertEqual(y.plan.selected,"direct")
                self.assertEqual(call.call_count,2)

    def test_unusable_generations_are_preserved(self):
        reader=OCR.vision("glm-ocr",port=8010)
        for content,finish,warning in [
            ("This is truncated", "length", "output-truncated"),
            ("", "stop", "empty-output"),
            ("repeat me "*8, "stop", "repeated-output"),
            ("unexpected", "other", "unexpected-stop"),
            ("1O2", "stop", "check-numeric-lookalike")]:
            with patch.object(reader.engine,"_generate",return_value=(content,finish)):
                x=reader.read(self.frame)
                self.assertEqual(x.raw,x.text)
                self.assertIn(warning,x.warnings)
                self.assertTrue(x.review_required)

    def test_protected_boxes_do_not_reach_the_server(self):
        reader=OCR.vision("glm-ocr",port=8010)
        with patch.object(reader.engine,"_generate") as generate:
            for args in (dict(kind="code"),dict(protected_boxes=[(0,1,10,20)]),dict(max_retries=1)):
                with self.assertRaises(ValueError):
                    reader.read(self.frame,**args)
            generate.assert_not_called()

    def test_local_transport_and_prompt(self):
        for name,prompt in PROMPTS.items():
            reader=OCR.vision(name,port=8131,api_key="demo",max_tokens=111)
            with patch("adaptive_ocr.vision.HTTPConnection") as connect:
                con=connect.return_value
                response=con.getresponse.return_value
                response.status=200
                response.read.return_value=b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}'
                x=reader.read(self.frame, mode="direct")
                self.assertEqual(x.text,"OK")
                connect.assert_called_once_with("127.0.0.1",port=8131,timeout=120)
                method,path,data,headers=con.request.call_args.args
                self.assertEqual((method,path),("POST","/v1/chat/completions"))
                self.assertEqual(headers["Authorization"],"Bearer demo")
                body=json.loads(data)
                self.assertEqual(body["max_tokens"],111)
                parts=body["messages"][0]["content"]
                self.assertEqual(parts[1]["text"],prompt)
                self.assertTrue(parts[0]["image_url"]["url"].startswith("data:image/png;base64,"))
                con.close.assert_called_once()

    def test_failure_is_not_a_blank_page(self):
        reader=OCR.vision("glm-ocr",port=8030)
        with patch("adaptive_ocr.vision.HTTPConnection") as connect:
            con=connect.return_value
            response=con.getresponse.return_value
            for status in (302,401,500):
                response.status=status
                with self.assertRaises(RuntimeError):
                    reader.read(self.frame)
            self.assertEqual(connect.call_count,3)
            response.status=200
            response.read.return_value=b"x"*1048577
            with self.assertRaises(ValueError):
                reader.read(self.frame)
            con.request.side_effect=TimeoutError
            with self.assertRaises(RuntimeError):
                reader.read(self.frame)
            self.assertEqual(con.close.call_count,5)
