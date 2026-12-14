"""No model files required for the English review or Python syntax tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import OCRLine, paddle_lines, review_english, review_python, review_page


class EnglishTests(unittest.TestCase):
    def test_original_offsets(self):
        raw = "The optional arqument is passed to the function."
        result = review_english(raw)
        self.assertEqual(result.text, raw.replace("arqument", "argument"))
        finding, = result.findings
        self.assertEqual(raw[finding.start:finding.end], finding.raw)
        self.assertEqual(finding.status, "suggestion")
        self.assertIn("optional", finding.evidence)

    def test_real_word_only_asks(self):
        for raw, suggestion in [("I am a big FUN of the singer.", "FAN"),
                                ("The boolean flag is true or fake.", "false")]:
            result = review_english(raw)
            self.assertEqual(result.text, raw)
            self.assertEqual(result.findings[0].proposed, suggestion)
            self.assertEqual(result.findings[0].status, "review")

    def test_clean_controls(self):
        for raw in ("We have fun at the concert.", "A fake ticket.", "I urge you to read this.",
                    "Use a dict with a list.", "The block is valid.", "The flag is false.",
                    "Surface temperature was measured.", "The nodule was observed during training."):
            self.assertEqual(review_english(raw).text, raw)

    def test_context_boundaries(self):
        for gap in [". ", "? ", "\n\n", "\t", "  ", " key123 "]:
            raw = "optional"+gap+"arqument"
            self.assertEqual(review_english(raw).text, raw)
        self.assertEqual(review_english("optional\narqument").text, "optional\nargument")

    def test_private_spans_and_paths(self):
        text = "optional arqument"
        for span in [(0,8),(8,9),(11,12)]:
            self.assertEqual(review_english(text, protected_spans=[span]).text, text)
        for s in ("https://example.org/arqument", "a@arqument.org", "object.arqument",
                  "arqument_0", "\x60arqument\x60", "arqument/file"):
            self.assertEqual(review_english("optional "+s).text, "optional "+s)

    def test_project_hint_is_data_only(self):
        raw = "Check the sensor reading in the nodel."
        r = review_english(raw, terms={"model":["sensor"]})
        self.assertTrue(r.text.endswith("model."))
        self.assertEqual(review_english(raw).text,raw)

    def test_paragraph_evidence(self):
        raw = "Verify the arqument. This argument matters."
        self.assertEqual(review_english(raw).text, raw.replace("arqument","argument"))
        self.assertEqual(review_english(raw.replace(". ", ".\n\n")).findings, ())

    def test_case_and_exception(self):
        raw = "This can raise ValucError."
        r = review_english(raw)
        self.assertEqual(r.text, raw)
        self.assertEqual(r.findings[0].proposed,"ValueError")
        self.assertEqual(r.findings[0].status,"review")
        self.assertFalse(review_english("This can raise ValueError.").findings)

    def test_bounded_model(self):
        class Predictor:
            count = 0
            def predict(self,left,right):
                self.count += 1
                return [("argument",.65)]
        model = Predictor()
        raw = "We can use the arqument. We can use the arqument."
        r = review_english(raw,predictor=model,max_masks=1)
        self.assertEqual((model.count,r.masks),(1,1))
        self.assertEqual(r.text.count("argument"),1)
        self.assertEqual(review_english(raw,predictor=model,max_masks=0).text,raw)

    def test_retry_cannot_replace_valid_with_invalid(self):
        x = OCRLine("The block is ready", (0,1,100,12),.80)
        result = review_page([x], bands=[x.box], mode="full",retry=lambda _:("The biock is ready",.98))
        self.assertEqual(result.text,x.text)
        self.assertIn("original-word-veto-0",result.flags)

    def test_page_opt_out_and_protection(self):
        x = OCRLine("The optional arqument", (2,0,160,13))
        self.assertTrue(review_page([x]).text.endswith("argument"))
        self.assertEqual(review_page([x],english=False).text,x.text)
        self.assertEqual(review_page([x],protected_boxes=[(0,0,1,1)]).text,x.text)

    def test_han_unchanged(self):
        x = OCRLine("可选参数 optional arqument", (0,1,200,12))
        self.assertIsNone(review_page([x]).analysis)

    def test_adaptive_gap_budget_and_explicit_limit(self):
        bands = [(0,12*i,190,12*i+10) for i in range(8)]
        def read(_):
            return "the quick brown fox jumps", .99
        r = review_page([], bands=bands, retry=read)
        self.assertEqual(len(r.text.splitlines()),6)
        self.assertIn("extended-english-budget",r.flags)
        for n in (0,1,3,4,7):
            r = review_page([], bands=bands, retry=read, max_retries=n)
            self.assertEqual(len(r.text.splitlines()),n)
            self.assertNotIn("extended-english-budget",r.flags)
        self.assertEqual(len(review_page([],bands=bands,retry=read,english=False).text.splitlines()),3)
        self.assertEqual(len(review_page([],bands=bands,retry=lambda _:("中文段落",.99)).text.splitlines()),3)
        self.assertEqual(len(review_page([],bands=bands,retry=lambda _:("the quick brown fox",.91)).text.splitlines()),3)

    def test_independent_evidence_for_budget(self):
        bands = [(0,12*i,100,12*i+10) for i in range(5)]
        calls = []
        def read(req):
            calls.append(req)
            if len(calls)==2:
                return "many words can be read",.99
            return "x",.01
        review_page([],bands=bands,retry=read)
        self.assertEqual(len(calls),3)

    def test_blank_boxes(self):
        r = paddle_lines(dict(rec_texts=["", "word", " "],rec_scores=[0,.9,.1],
                              rec_boxes=[[0,0,1,1],[2,2,20,12],[1,1,2,2]]))
        self.assertEqual([x.text for x in r],["word"])

    def test_bad_arguments(self):
        for kwargs in [dict(max_masks=-1),dict(max_masks=True),dict(terms={"word":"text"}),
                       dict(terms={"bad/name":["name"]}),dict(protected_spans=[(2,100)])]:
            with self.assertRaises(ValueError):
                review_english("short",**kwargs)
        with self.assertRaises(ValueError):
            review_page([],english="yes")

    def test_standalone_cli(self):
        argv = [sys.executable,"-I","-B",str(SCRIPTS/"english.py"),"-"]
        r = json.loads(subprocess.check_output(argv,input=b"optional arqument"))
        self.assertEqual(r["text"],"optional argument")
        r = json.loads(subprocess.check_output(argv+["--python"],input=b"def f(x)\n    return x"))
        self.assertEqual(r["text"],"def f(x):\n    return x")


class PythonTests(unittest.TestCase):
    def test_header_colon(self):
        for raw in ["def f(x)\n    return x", "def f(x);\n    return x"]:
            r = review_python(raw)
            self.assertEqual(r.text,"def f(x):\n    return x")
            self.assertEqual(r.status,"suggestion")
            self.assertEqual(r.raw,raw)

    def test_multiline_group(self):
        s = "def f():\n    return dict(\n        a=1,\n        b=2"
        self.assertEqual(review_python(s).text,s+"\n    )")

    def test_bracket_and_symbol(self):
        for raw, want in [("x = [1,2)", "x = [1,2]"),("print(1","print(1)"),
                          ("x ＝ 123", "x = 123")]:
            self.assertEqual(review_python(raw).text,want)

    def test_preserve_valid_operators_and_literals(self):
        for s in ["x - y","value = 'a ＝ b'","# for x in items;", "if x == 1:\n    pass",
                  "s = '''first\nx ＝ y\nlast'''"]:
            r = review_python(s)
            self.assertEqual((r.text,r.status),(s,"parsed"))

    def test_does_not_execute(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"never-created.txt"
            source = "from pathlib import Path\nPath("+repr(str(file))+").touch()"
            self.assertEqual(review_python(source).status,"parsed")
            self.assertFalse(file.exists())

    def test_no_fix_for_ambiguous_or_multiple_errors(self):
        for s in ["if x = 1:\n    pass","def f(x)\n    return [x", "name = 'missing",
                  "def f(x):\nreturn x\n    break\n  bad","result = ([value"]:
            self.assertEqual(review_python(s).text,s)

    def test_protected_header(self):
        raw = "if x\n    pass"
        self.assertEqual(review_python(raw,protected_spans=[(0,4)]).text,raw)

    def test_single_indent_and_duplicate_closer(self):
        self.assertEqual(review_python("def f():\nreturn 1").text, "def f():\n    return 1")
        self.assertEqual(review_python("x = f(1))").text,"x = f(1)")
        self.assertEqual(review_python("x = f(1) + y)").status,"review")

    def test_parser_cannot_override_visible_alignment(self):
        r = review_page([OCRLine("def f():",(3,0,60,13)),OCRLine("pass",(3,15,39,28))])
        self.assertEqual(r.analysis.status,"review")
        self.assertEqual(r.text,"def f():\npass")
        self.assertEqual(r.analysis.findings[0].status,"review")

    def test_limits(self):
        for raw in ["x"*33000,"x\x00","(\n"*500,"x+"*600]:
            self.assertEqual(review_python(raw).status,"skipped")

    def test_code_header_classification(self):
        r = review_page([OCRLine("def say():",(0,0,70,10)),OCRLine("pass",(28,14,56,24))])
        self.assertEqual((r.kind,r.analysis.status),("code","parsed"))


if __name__=="__main__":
    unittest.main()
