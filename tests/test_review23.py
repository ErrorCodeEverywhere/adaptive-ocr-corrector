"""Route compatibility, diagnostics and batch contracts. Model-free tests."""
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'skills/ocr-context-corrector/scripts'))
from adaptive_ocr import ImageResult, ImagePlan, OCRRouter, image_cli
from adaptive_ocr.router import _route
from adaptive_ocr.setup_check import local_paths, setup_report
from adaptive_ocr.vision_server import WEIGHTS

TEXT = "The optional argument is missing here."
BAD = TEXT.replace("argument", "arqument")
PLAN = ImagePlan("auto", "review", "original", 14, 1, 0, (140, 50))


def image(text):
    return ImageResult(text, text, PLAN, (), None, False)


def run(text, dissent, match=None):
    readings = {"glm-ocr": image(text), "paddle": image(dissent)}
    if match is not None:
        readings["paddleocr-vl"] = image(match)
    return _route(set(readings), readings.__getitem__, strategy="accurate",
                  kind="text", ink_height=14)


class ReviewPolicyTests(unittest.TestCase):
    def test_nonword_outlier_preserves_primary_and_evidence(self):
        out = run(TEXT, BAD, TEXT.replace(" is ", "\nis "))
        self.assertEqual(out.advisories, ("peer-spelling-outlier",))
        self.assertFalse(out.review_required)
        self.assertEqual(out.text, TEXT)
        self.assertEqual(out.edits, ())
        self.assertEqual(out.readings["paddle"].text, BAD)

    def test_a_second_vote_is_required(self):
        self.assertTrue(run(TEXT, BAD).review_required)
        self.assertTrue(run(TEXT, BAD, TEXT.lower()).review_required)
        self.assertTrue(run(TEXT, BAD, TEXT.replace("here.", "here!")).review_required)
        self.assertTrue(run(TEXT, BAD, TEXT.replace("argument", "argu ment")).review_required)

    def test_do_not_downgrade_meaningful_changes(self):
        for x, y in [("form", "from"), ("US", "UC"), ("1.10", "110"), ("-9", "9"),
                     ("Boris", "Borís"), ("François", "Franqois"), ("value_id","value-id"),
                     ("arg/word","arg/woid"), ("one more","more"),
                     ("mail@example.org", "mail@examp1e.org"),
                     ("2026-02-01","2026-01-02"),("word","wordd")]:
            main = "The sample says "+x+" in this field."
            candidate = main.replace(x, y)
            result = run(main, candidate, main)
            self.assertTrue(result.review_required, (x, y))
            self.assertFalse(result.advisories)
            self.assertEqual(result.text, main)

    def test_typography_around_identifier_only(self):
        x = 'Use "cache_key" for this example.'
        result = run(x, "Use “cache_key” for this example.")
        self.assertIn("peer-typography", result.advisories)
        self.assertEqual(result.text, x)
        self.assertTrue(run(x, 'Use "cachekey" for this example.').review_required)

    def test_invalid_overlapping_flag(self):
        with self.assertRaises(ValueError):
            OCRRouter.from_local(server=None, model_dir=None, profiles=[],
                                 detector="d", reader="r", overlap="yes")


@unittest.skipUnless(find_spec("numpy") and find_spec("cv2"), "optional image extras")
class ReaderTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame = np.full((50,140,3),255,dtype=np.uint8)

    def test_strict_review_and_caller_owned(self):
        with OCRRouter({k:Mock(read=Mock(return_value=image(t))) for k,t in
                        [("glm-ocr",TEXT),("paddle",BAD),("paddleocr-vl",TEXT)]},
                       strategy="accurate") as router:
            self.assertFalse(router._overlap)
            relaxed = router.read(self.frame)
            strict = router.read(self.frame, strict_review=True)
            self.assertFalse(relaxed.review_required)
            self.assertTrue(strict.review_required)
            self.assertEqual(relaxed.text,strict.text)
            self.assertEqual(strict.advisories,relaxed.advisories)
            self.assertEqual(strict.calls,relaxed.calls)
            with self.assertRaises(ValueError):
                router.read(self.frame,strict_review=1)

    def test_parallel_order_and_lifetime(self):
        started = threading.Event()
        ready = threading.Event()
        def first(*args,**kwargs):
            started.set()
            self.assertTrue(ready.wait(5))
            return image(TEXT)
        def second(*args,**kwargs):
            self.assertTrue(started.wait(5))
            ready.set()
            return image(TEXT)
        with OCRRouter({"glm-ocr":Mock(read=first), "paddle":Mock(read=second)}) as router:
            router._overlap=True
            out=router.read(self.frame,strategy="accurate")
            self.assertEqual(out.calls,("glm-ocr","paddle"))
            self.assertEqual(out.text,TEXT)
            self.assertFalse(out.failures)
        with self.assertRaises(RuntimeError):
            router.read(self.frame)

    def test_parallel_failure_keeps_usable_text(self):
        for failed in ("glm-ocr","paddle"):
            readers={k:Mock(read=Mock(return_value=image(TEXT))) for k in ("glm-ocr","paddle")}
            readers[failed].read.side_effect=OSError("secret")
            with OCRRouter(readers,strategy="accurate") as router:
                router._overlap=True
                result=router.read(self.frame)
                self.assertEqual(result.text,TEXT)
                self.assertEqual(result.failures,{failed:"OSError"})
                self.assertTrue(result.review_required)
                self.assertNotIn("secret",str(result))

    def test_no_extra_reader_in_fast(self):
        peer=Mock()
        with OCRRouter({"paddle":peer,"glm-ocr":Mock(read=Mock(return_value=image(TEXT)))}) as r:
            r._overlap=True
            self.assertEqual(r.read(self.frame,strategy="fast").calls,("glm-ocr",))
            self.assertIsNone(r._pool)
            peer.read.assert_not_called()


class SetupTests(unittest.TestCase):
    def test_pair_checks_do_not_execute_anything(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen") as start, \
                patch("adaptive_ocr.setup_check.find_spec",return_value=True):
            exe,models = local_paths(tmp)
            exe.parent.mkdir()
            models.mkdir()
            exe.write_bytes(b"test")
            exe.chmod(0o700)
            for filename in WEIGHTS["glm-ocr"]:
                (models/filename).write_bytes(b"GGUF")
            lines,ok=setup_report(server=exe,model_dir=models)
            self.assertTrue(ok)
            self.assertTrue(any("both GGUF" in line for line in lines))
            self.assertFalse(setup_report(server=exe,model_dir=models,profiles=["qwen3-vl"])[1])
            (models/WEIGHTS["glm-ocr"][0]).write_bytes(b"bad")
            self.assertFalse(setup_report(server=exe,model_dir=models)[1])
            start.assert_not_called()

    def test_missing_dependencies(self):
        with patch("adaptive_ocr.setup_check.find_spec",return_value=None), \
                patch.object(sys,"argv",["image","--doctor"]), \
                redirect_stdout(StringIO()) as out, self.assertRaises(SystemExit) as err:
            image_cli.main()
        self.assertEqual(err.exception.code,1)
        self.assertIn("pip install",out.getvalue())

    def test_incompatible_flags(self):
        for args in (["--doctor",__file__], ["--local-dir","abc","--port","80",__file__],
                     ["--engine","windows","--serial",__file__],
                     ["--engine","windows","--text",__file__,__file__],
                     ["--engine","windows","--strict-review",__file__]):
            with patch.object(sys,"argv",["image",*args]),redirect_stderr(StringIO()),self.assertRaises(SystemExit):
                image_cli.main()

    def test_batch_reuses_one_context_and_preserves_single_schema(self):
        for n in (1,3):
            with patch.object(sys,"argv",["image","--engine","windows"]+[__file__]*n), \
                    patch.object(image_cli,"_reader") as create,patch.object(sys,"stdout") as out:
                out.buffer=BytesIO()
                reader=create.return_value.__enter__.return_value
                reader.read.return_value=image(TEXT)
                image_cli.main()
                create.assert_called_once()
                self.assertEqual(reader.read.call_count,n)
                raw=out.buffer.getvalue()
                if n==1:
                    self.assertEqual(json.loads(raw)["text"],TEXT)
                else:
                    lines=[json.loads(line) for line in raw.splitlines()]
                    self.assertEqual([x["index"] for x in lines],list(range(n)))
                    self.assertTrue(all(x["result"]["text"]==TEXT for x in lines))
