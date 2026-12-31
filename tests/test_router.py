"""Offline tests. No models, accounts or network connections are needed."""
import contextlib
import io
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCRRouter, OCRLine, ImageResult, ImagePlan, image_cli
from adaptive_ocr.router import _route, _confirm
from adaptive_ocr.vision import _review_region

PLAN = ImagePlan("auto","review","original-size",15,1,0,(250,80))
GOOD = "This example has enough words for a test."


def reading(text=GOOD, warnings=(), lines=()):
    return ImageResult(text,text,PLAN,lines,None,bool(warnings),warnings)


def run(values, strategy="balanced", ink=14, kind="auto"):
    def fetch(name):
        v=values[name]
        if isinstance(v,Exception):
            raise v
        return reading(v) if isinstance(v,str) else v
    return _route(set(values),fetch,strategy=strategy,ink_height=ink,kind=kind)


class RoutingTests(unittest.TestCase):
    def test_limited_readers_and_thresholds(self):
        engines={"paddle":GOOD,"paddleocr-vl":GOOD}
        self.assertEqual(run(engines,ink=9).primary,"paddleocr-vl")
        self.assertEqual(run(engines,ink=10).primary,"paddle")
        self.assertEqual(run(engines,ink=9,strategy="fast").calls,("paddle",))
        self.assertEqual(run({"windows":GOOD,"tesseract-js":GOOD},ink=6).primary,"tesseract-js")

    def test_no_weak_signal(self):
        readers={"glm-ocr":GOOD,"paddle":GOOD,"qwen3-vl":GOOD}
        self.assertEqual(run(readers).calls,("glm-ocr",))
        self.assertEqual(run(readers,ink=8).calls,("glm-ocr","paddle"))
        self.assertEqual(run(readers,"accurate").calls,("glm-ocr","paddle"))

    def test_low_line_score_without_vision_confidence(self):
        line=OCRLine("sample",(0,0,60,15),.82)
        out=run({"paddle":reading(lines=(line,)),"windows":GOOD})
        self.assertEqual(out.calls,("paddle","windows"))
        self.assertIn("low-line-score",out.warnings)
        self.assertEqual(out.reason,"low-line-score")
        strong=OCRLine("sample",(0,0,60,15),.99)
        out=run({"paddle":reading(lines=(strong,)),"windows":GOOD})
        self.assertEqual(out.calls,("paddle",))

    def test_layout_stays_local(self):
        for kind in ("columns","table","code"):
            self.assertEqual(run({"glm-ocr":GOOD,"windows":GOOD},kind=kind).calls,("windows",))
            with self.assertRaises(ValueError):
                run({"glm-ocr":GOOD},kind=kind)

    def test_fallback_keeps_incomplete_result(self):
        bad=reading("cut short",("output-truncated",))
        result=run({"glm-ocr":bad,"paddle":GOOD})
        self.assertEqual((result.raw,result.text,result.primary),("cut short",GOOD,"paddle"))
        self.assertTrue(result.review_required)
        self.assertIn("fallback-used",result.warnings)

    def test_failure_and_all_empty(self):
        r=run({"glm-ocr":RuntimeError("private path"),"windows":GOOD})
        self.assertEqual(r.failures,{"glm-ocr":"RuntimeError"})
        self.assertNotIn("private path",str(r))
        with self.assertRaises(RuntimeError):
            run({"glm-ocr":OSError("test")})
        empty=run({"glm-ocr":"","qwen3-vl":""})
        self.assertIn("no-complete-reading",empty.warnings)
        self.assertTrue(empty.review_required)

    def test_sensitive_tokens_and_real_words(self):
        for old,new in [("1.00","100"),("4","-4"),("AB_017","AB_018"),
                        ("C:/lib","C:/bin"),("€50","$50"),("urge","large"),
                        ("FUN","FAN"),("form","from"),("enable","disable")]:
            t="Please leave "+old+" as printed."
            candidate=t.replace(old,new)
            r=run({"glm-ocr":t,"paddle":candidate,"paddleocr-vl":candidate,
                   "qwen3-vl":candidate},"accurate")
            self.assertEqual(r.text,t)
            self.assertEqual(r.edits,())
            self.assertTrue(r.review_required)

    def test_numeric_disagreement_vetoes_other_changes(self):
        r=run({"glm-ocr":"This arqument costs 5.00 now.",
               "paddle":"This argument costs 500 now.",
               "paddleocr-vl":"This argument costs 500 now."})
        self.assertEqual(r.raw,r.text)
        self.assertIn("protected-token-disagreement",r.warnings)
        self.assertNotIn("confirmed-spelling",r.warnings)

    def test_one_unknown_word_and_offsets(self):
        src="The optional arqument is missing."
        fixed=src.replace("arqument","argument")
        r=run({"glm-ocr":src,"paddle":fixed,"paddleocr-vl":fixed},ink=7)
        self.assertEqual(r.text,fixed)
        self.assertEqual(r.primary_text,src)
        self.assertTrue(r.review_required)
        e,=r.edits
        self.assertEqual(src[e['start']:e['end']],"arqument")
        self.assertEqual(set(e['support']),{"paddle","paddleocr-vl"})
        self.assertEqual(_confirm(src,{"paddleocr-vl":fixed,"qwen3-vl":fixed}),(src,()))

    def test_name_needs_three_matching_peers(self):
        a="This note names Franqois as editor."
        b=a.replace("Franqois","François")
        inputs={"glm-ocr":a,"paddle":b,"paddleocr-vl":b}
        self.assertEqual(run(inputs,"accurate").text,a)
        inputs["qwen3-vl"]=b
        r=run(inputs,"accurate")
        self.assertEqual(r.text,b)
        self.assertEqual(r.edits[0]["reason"],"confirmed-name")
        inputs["qwen3-vl"]=a
        self.assertEqual(run(inputs,"accurate").text,a)

    def test_single_reader_is_not_consensus(self):
        r=run({"qwen3-vl":GOOD},"accurate")
        self.assertEqual(r.text,GOOD)
        self.assertIn("no-independent-check",r.warnings)

    def test_no_identifier_edits(self):
        for prefix,suffix in [("", "()"),("dir/",""),("code_",""),("","@test.org"),("","-one")]:
            a="The optional "+prefix+"arqument"+suffix+" is absent."
            b=a.replace("arqument","argument")
            self.assertEqual(_confirm(a,{"paddle":b,"qwen3-vl":b}),(a,()))

    def test_disallow_ambiguous_configs(self):
        same=Mock()
        for values in ({},{"custom":same},{"glm-ocr":same,"paddle":same}):
            with self.assertRaises(ValueError):
                OCRRouter(values)
        with self.assertRaises(ValueError):
            OCRRouter({"glm-ocr":same},strategy="unknown")
        with self.assertRaises(ValueError):
            OCRRouter.from_local(server="x",model_dir="x",profiles=["glm-ocr","glm-ocr"])
        with self.assertRaises(ValueError):
            OCRRouter.from_local(server="x",model_dir="x",detector="x")
        with self.assertRaises(ValueError):
            OCRRouter({"paddle":same}).read("missing.png",protected_boxes=[(1,2,3,4)])

    def test_cli_checks(self):
        for opts in (["--engine","auto"], ["--strategy","balanced"],
                     ["--engine","auto","--port","8888"], ["--engine","auto","--mode","direct"],
                     ["--engine","auto","--model-dir","models"],
                     ["--engine","auto","--profiles","glm-ocr","--detector","x","--reader","y"]):
            with patch.object(sys,"argv",["image",__file__,*opts]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                image_cli.main()

    @unittest.skipUnless(find_spec("cv2") and find_spec("numpy"),"Optional image dependencies")
    def test_contexts_open_once_and_only_on_demand(self):
        import numpy as np
        calls=[]
        @contextlib.contextmanager
        def make():
            calls.append("open")
            try:yield Mock(read=Mock(return_value=reading()))
            finally:calls.append("close")
        other=Mock()
        reader=OCRRouter(factories={"glm-ocr":make,"windows":other})
        with reader:
            for _ in range(2):reader.read(np.full((20,200,3),255,dtype=np.uint8))
            self.assertEqual(calls,["open"])
        self.assertEqual(calls,["open","close"])
        other.assert_not_called()
        with self.assertRaises(RuntimeError):reader.read(None)


class DecorationTests(unittest.TestCase):
    def test_prose_preview_and_raw_offsets(self):
        raw=r"Please use \(\underline{\text{first\_key}}\) and \(\underline{\text{clear()}}\) for the next run."
        r=_review_region(raw,"stop","paddleocr-vl",PLAN)
        self.assertEqual(r.text,"Please use first_key and clear() for the next run.")
        self.assertEqual(r.raw,raw)
        self.assertTrue(r.review_required)
        self.assertEqual(len(r.format_edits),2)
        for item in r.format_edits:
            self.assertEqual(raw[item['start']:item['end']],item['raw'])

    def test_verbatim_and_ambiguous_inputs(self):
        from dataclasses import replace
        word=r"\(\underline{\text{alpha}}\)"
        for value in (word,"Show the literal command "+word+" to the user.",
                      "The formula is "+word+r" and \(x\).",
                      "Check the value "+word.replace("alpha","01.25")+" very carefully.",
                      "Check the symbol "+word.replace("alpha","x+y")+" before continuing.",
                      "Check the text "+word[:-2]+" in the next paragraph."):
            self.assertEqual(_review_region(value,"stop","paddleocr-vl",PLAN).text,value)
        raw="Please put "+word+" in the next line."
        self.assertEqual(_review_region(raw,"stop","paddleocr-vl",replace(PLAN,selected="direct")).text,raw)
        self.assertEqual(_review_region(raw,"length","paddleocr-vl",PLAN).text,raw)
        self.assertFalse(_review_region(raw,"stop","glm-ocr",PLAN).format_edits)
