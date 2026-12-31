"""Public contracts for opt-in page checks. No OS OCR, model or download required."""
import json
from pathlib import Path
import sys
import unittest
from importlib.util import find_spec
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/ocr-context-corrector/scripts'))
from adaptive_ocr import OCR, OCRLine, Pipeline, export_batch, run_batch

class SharedReview(unittest.TestCase):
    def test_keep_existing_callback_and_reject_unavailable_review(self):
        calls=[]
        def read(value):
            calls.append(value)
            return "Sensor B17 is ready."
        self.assertEqual(Pipeline(read,preprocessing=False).run("img").text,"Sensor B17 is ready.")
        with self.assertRaisesRegex(ValueError,"Windows"):
            Pipeline(read,review_policy="shared")
        self.assertEqual(calls,["img"])

    @unittest.skipUnless(all(find_spec(n) for n in ("numpy","PIL","cv2")), "image extras")
    def test_windows_page_and_export_retain_risk_and_original(self):
        import tempfile
        class Reader:
            backend="windows"
            def read_lines(self, frame):
                return (OCRLine("Sample B17 was held for 35 minutes.",(6,6,150,24)),)
        with OCR(Reader()) as reader, Pipeline(reader,review_policy="shared") as pipe:
            source=ROOT/"examples/first-page.png"
            page=pipe.run(source)
            self.assertIn("B17",page.raw)
            self.assertTrue(page.review_required)
            self.assertIn("verify-values",page.warnings)
            self.assertEqual(page.review_evidence["policy"],"shared")
            self.assertTrue(page.review_evidence["regions"])
            with tempfile.TemporaryDirectory() as d:
                (Path(d)/"one.png").write_bytes(source.read_bytes())
                row=run_batch(d,pipeline=pipe)[0]
                self.assertEqual(row["status"],"ok")
                record=json.loads(export_batch([row],"json"))["items"][0]
                self.assertEqual(record["review_evidence"],page.review_evidence)
                self.assertEqual(record["warnings"],list(page.warnings))
                self.assertEqual(record["final"],page.text)
                self.assertFalse(record["confirmed"])

    @unittest.skipUnless(all(find_spec(n) for n in ("numpy","PIL","cv2")), "image extras")
    def test_empty_image_has_one_explicit_warning(self):
        class Empty:
            backend="windows"
            def read_lines(self, frame):
                return ()
        with OCR(Empty()) as reader, Pipeline(reader,review_policy="shared") as pipe:
            page=pipe.run(ROOT/"examples/first-page.png")
            self.assertFalse(page.text.strip())
            self.assertTrue(page.review_required)
            self.assertEqual(page.warnings.count("empty-reading"),1)

    def test_no_extra_metadata_in_evidence_export(self):
        row=dict(name="scan.png",status="ok",raw="A",reading="A",preview="A",final="A")
        row["review_evidence"]=dict(policy="shared",regions=[[0,1,40,50]],
            views=[dict(source="page",text="A",reference="not for export")],answer="not for export")
        self.assertNotIn(b"not for export",export_batch([row],"json"))
        row["review_evidence"]["views"][0]["source"]="reference"
        with self.assertRaises(ValueError):
            export_batch([row],"json")

    def test_disabled_or_incompatible_review_options_fail_before_reading(self):
        class Reader:
            backend="windows"
            def read_lines(self, frame):
                raise AssertionError("unexpected call")
        with OCR(Reader()) as reader:
            with self.assertRaises(ValueError):
                Pipeline(reader,review_policy="unknown")
            with self.assertRaises(ValueError):
                Pipeline(reader,review_policy="shared",preprocessing=False)

    @unittest.skipUnless(all(find_spec(n) for n in ("numpy","PIL","cv2")), "image extras")
    def test_requested_strict_notice_survives_agreement(self):
        class Reader:
            backend="windows"
            def read_lines(self,frame):
                return (OCRLine("The new library is open all day.",(4,4,180,20)),)
        with OCR(Reader()) as reader, Pipeline(reader,review_policy="shared") as pipe:
            row=pipe.run(ROOT/"examples/first-page.png",strict_review=True)
            self.assertTrue(row.review_required)
            self.assertIn("single-region",row.warnings)

    def test_cli_refuses_lossy_shared_output_before_opening_reader(self):
        import subprocess
        script=ROOT/"skills/ocr-context-corrector/scripts/pipeline.py"
        for options in (["run","unused.png","--text"],["batch","unused","out.csv"]):
            p=subprocess.run([sys.executable,"-B","-I",str(script),*options,
                              "--engine","windows","--review-policy","shared"],capture_output=True)
            self.assertEqual(p.returncode,2)
            self.assertIn(b"JSON",p.stderr)
