"""The core and CLI stay usable without Paddle, PowerShell or Node installed."""
import contextlib
import io
from importlib.util import find_spec
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, OCRLine, image_cli
from adaptive_ocr.engines import _Worker


class EngineTests(unittest.TestCase):
    def test_options(self):
        for args in ([], ["--engine", "tesseract-js"], ["--engine", "windows", "--detector", "."],
                     ["--engine", "windows", "--reader", ".", "--mode", "pad"],
                     ["--engine", "windows", "--module-dir", "."]):
            with patch.object(sys, "argv", ["image", __file__, *args]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
                image_cli.main()
            self.assertEqual(e.exception.code, 2)

    def test_worker_files(self):
        for file in ("windows.ps1", "tesseract.cjs"):
            self.assertTrue(Path(image_cli.__file__).with_name(file).is_file())

    def test_missing_data(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            OCR.tesseract_js(tmp, tmp)

    def test_missing_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("package.json", "eng.traineddata.gz"):
                (Path(tmp)/name).touch()
            with patch("shutil.which", return_value=None), self.assertRaises(OSError):
                OCR.tesseract_js(tmp, Path(tmp)/"eng.traineddata.gz")

    def test_windows_host(self):
        with patch("adaptive_ocr.engines.os.name", "posix"), self.assertRaises(OSError):
            OCR.windows()


@unittest.skipUnless(all(find_spec(m) for m in ("numpy","cv2","PIL")), "Image dependencies")
class NativeTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame = np.full((42, 160, 3), 255, dtype=np.uint8)
        for y in (2, 16, 30):
            self.frame[y:y+8, 10:130] = 0

    def test_native_coordinates_and_score(self):
        sizes = []
        class Lines:
            def read_lines(self, frame):
                sizes.append(frame.shape)
                return [OCRLine("Hello", (52, 36, 292, 52))]
        with OCR(Lines()) as engine:
            result = engine.read(self.frame)
        self.assertEqual(sizes, [(148,384,3)])
        self.assertIsNone(result.lines[0].score)
        self.assertEqual(result.plan.source_box(result.lines[0].box), (10,2,130,10))
        self.assertEqual(result.raw, "Hello")
        self.assertTrue(all(d.candidate is None for d in result.layout.decisions))

    def test_native_validation(self):
        class Lines:
            def read_lines(self, frame):
                return [row]
        for row in [OCRLine("x",(0,1,200,30)), "bad"]:
            with self.assertRaises(ValueError):
                OCR(Lines(), mode="direct").read(self.frame)

    def test_native_retry_protection(self):
        class Empty:
            def read_lines(self, frame):
                return []
        class Reader:
            count = 0
            def predict(self, frame):
                self.count += 1
                return [dict(rec_text="sample line", rec_score=.99)]
        r = Reader()
        engine = OCR(Empty(), recognizer=r)
        engine.read(self.frame, protected_boxes=[(0,0,160,42)])
        self.assertEqual(r.count,0)
        engine.read(self.frame, max_retries=1)
        self.assertEqual(r.count,1)

    def test_worker_empty_reuse_and_cleanup(self):
        script = "import sys\nfor line in sys.stdin:print('[]',flush=True)"
        worker = _Worker([sys.executable,"-I","-c",script])
        with OCR(worker, mode="direct") as engine:
            self.assertTrue(engine.read(self.frame).review_required)
            proc = worker.process
            self.assertEqual(engine.read(self.frame).lines, ())
            self.assertIs(proc, worker.process)
        self.assertIsNotNone(proc.poll())
        self.assertIsNone(worker.process)

    def test_broken_worker_is_not_an_empty_page(self):
        for result in ("print('{}')", "print('bad')", "pass"):
            worker = _Worker([sys.executable, "-I", "-c", "input();" + result])
            with self.assertRaises((ValueError, RuntimeError)):
                OCR(worker).read(self.frame)
            self.assertIsNone(worker.process)

    def test_opt_in_routing(self):
        class Fake:
            def read_lines(self, frame):
                return []
            def predict(self, crop):
                return [dict(rec_text="line sample", rec_score=.99)]
        fake = Fake()
        fake.backend = "windows"
        with OCR(fake, recognizer=fake) as reader:
            self.assertEqual(reader.read(self.frame).plan.reason, "windows-native-retry")
            self.assertEqual(reader.read(self.frame, max_retries=0).plan.scale, 2)
            self.assertEqual(reader.read(self.frame, mode="enlarge_review").plan.scale, 2)
        self.assertEqual(OCR(fake).read(self.frame).plan.scale, 2)
        fake.backend = "tesseract-js"
        self.assertEqual(OCR(fake).read(self.frame).plan.scale, 2)
        self.frame[2:13,10:130]=0
        self.frame[16:27,10:130]=0
        self.frame[30:41,10:130]=0
        r = OCR(fake).read(self.frame)
        self.assertEqual((r.plan.reason,r.plan.padding),("tesseract-keep-size",0))
        self.assertEqual(OCR(fake).read(self.frame, mode="pad").plan.padding,32)
