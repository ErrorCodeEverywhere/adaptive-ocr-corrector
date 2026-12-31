"""Multi-engine tests use inert strings and independent local callbacks."""
from pathlib import Path
import json
import sys
import subprocess
import unittest
from threading import Barrier

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0,str(SCRIPTS))
from adaptive_ocr import EngineText, review_document, review_joint, recognize_joint

A="The sampxe was clear and easy to read."
B="The sample was clear and easy to read."


class JointTests(unittest.TestCase):
    def test_agreement_and_primary_audit(self):
        row=review_joint({"a":A,"b":B,"c":B},primary="a")
        self.assertEqual((row.raw,row.merged,row.text),(A,B,B))
        self.assertEqual(row.edits[0]["support"],["b","c"])
        e=row.edits[0]
        self.assertEqual(row.raw[e["start"]:e["end"]],"x")

    def test_single_engine_is_the_old_path(self):
        raw="Temperature changes. The temperalure rose."
        self.assertEqual(review_joint({"p":raw},primary="p").text,review_document(raw).text)

    def test_no_automatic_spelling_change_on_single_vote_or_tie(self):
        for readings in ({"a":A,"b":B},{"a":A,"b":B,"c":A},
                         {"a":A,"b":B,"c":B.replace("sample","sampye")}):
            self.assertEqual(review_joint(readings,primary="a").merged,A)

    def test_confidence_and_lexical_guard(self):
        r=review_joint({"a":EngineText(A,.99),"b":B,"c":B},primary="a")
        self.assertEqual(r.merged,A)
        self.assertTrue(r.disagreements)
        raw="A wetter climate in this area"
        other=raw.replace("wetter","better")
        self.assertEqual(review_joint({"a":raw,"b":other,"c":other},primary="a").merged,raw)

    def test_chinese_two_votes(self):
        bad="这项研究深讨了文档的结构和分布。"
        good=bad.replace("深","探")
        r=review_joint({"a":bad,"b":good,"c":good},primary="a")
        self.assertEqual(r.merged,good)

    def test_filtered_peer_cannot_vote(self):
        r=review_joint({"a":A,"b":"A different title","c":B},primary="a")
        self.assertEqual(r.excluded,{"b":"unaligned"})
        self.assertEqual(r.merged,A)

    def test_spacing_without_altering_characters(self):
        raw="This LargeLanguageModel was evaluated."
        alt="This Large Language Model was evaluated."
        r=review_joint({"a":raw,"b":alt},primary="a")
        self.assertEqual(r.merged,alt)
        self.assertEqual(r.edits[0]["basis"],"spacing")

    def test_protected_span_and_shift(self):
        text="A LargeLanguageModel. Temperature and temperalure."
        peer=text.replace("LargeLanguageModel","Large Language Model")
        start=text.index("temperalure")
        r=review_joint({"a":text,"b":peer},primary="a",protected_spans=[(start,len(text)-1)])
        self.assertEqual(r.text,peer)
        r=review_joint({"a":text,"b":peer},primary="a",protected_spans=[(0,len(text))])
        self.assertEqual(r.text,text)

    def test_digits_paths_and_identifiers(self):
        for raw in ["Check row 1234 exactly now","Check row sampxe02 carefully",
                    "Check folder/sampxe today","Check sampxe_code today"]:
            peer=raw.replace("1234","1235").replace("sampxe","sample")
            self.assertEqual(review_joint({"p":raw,"b":peer,"c":peer},primary="p").merged,raw)

    def test_selective_skips_clean_input(self):
        def fail(image):
            self.fail("A spare engine was called")
        r=recognize_joint(b"test",{"a":lambda x:EngineText(B,.98),"b":fail},primary="a")
        self.assertEqual((r.trigger,list(r.readings),r.failures),("primary-only",["a"],{}))

    def test_selective_low_score(self):
        engines={"a":lambda x:EngineText(A,.5),"b":lambda x:B,"c":lambda x:B}
        r=recognize_joint("file",engines,primary="a")
        self.assertEqual((r.trigger,r.text),("weak-reading",B))
        self.assertEqual(recognize_joint("file",engines,primary="a",strategy="single").text,A)

    def test_parallel_true_and_deterministic(self):
        barrier=Barrier(3, timeout=5)
        def recognize(value):
            def read(image):
                barrier.wait()
                return value
            return read
        r=recognize_joint(None,{"c":recognize(B),"a":recognize(A),"b":recognize(B)},
                          primary="a",strategy="parallel")
        self.assertEqual(r.text,B)
        self.assertEqual(r.edits[0]["support"],["b","c"])

    def test_partial_failure_does_not_leak_error_message(self):
        def fail(image):
            raise RuntimeError("private path")
        for mode in ("parallel","serial","selective"):
            r=recognize_joint(b"one",{"a":lambda x:A,"b":fail},primary="a",strategy=mode)
            self.assertEqual(r.failures,{"b":"RuntimeError"})
            self.assertEqual(r.text,A)
        with self.assertRaises(RuntimeError):
            recognize_joint(None,{"p":fail},primary="p")

    def test_input_validation(self):
        for v in [True,-1,1.01,float("nan"),"97"]:
            with self.assertRaises(ValueError):
                EngineText("text",v)
        with self.assertRaises(ValueError):
            review_joint({"a":A},primary="other")
        with self.assertRaises(ValueError):
            review_joint({"a":A},primary="a",protected_spans=[(0,len(A)+1)])
        with self.assertRaises(ValueError):
            recognize_joint(None,{"a":"ocr"},primary="a")

    def test_skill(self):
        cmd=[sys.executable,"-I","-B",str(SCRIPTS/"joint.py"),"--primary","paddle",str(ROOT/"examples/joint.json")]
        r=json.loads(subprocess.check_output(cmd))
        self.assertEqual(r["text"],B)


if __name__=="__main__":
    unittest.main()
