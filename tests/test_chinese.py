"""Han correction, case boundaries and vetoes. No network or model required."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import review_document, segment_chinese


class MaskProbe:
    def __init__(self):
        self.calls = []

    def predict_char(self, left, raw, right):
        self.calls.append((left, raw, right))
        if raw == "嚣":
            return "器", .999, .0001
        return None


class ChineseReview(unittest.TestCase):
    def test_segment(self):
        parts = segment_chinese("使用机器学习。")
        self.assertIn("机器", parts)
        self.assertEqual("".join(parts), "使用机器学习")

    def test_automatic_and_explicit(self):
        raw = "玑器学习使用LargeLanguageModel。"
        expected = "机器学习使用Large Language Model。"
        for lang in ["zh", "mixed", "auto"]:
            result = review_document(raw, language=lang)
            self.assertEqual(result.text, expected)
            self.assertEqual(result.readings[0].raw, raw)
            for edit in result.readings[0].evidence["edits"]:
                self.assertEqual(raw[edit["start"]:edit["end"]], edit["raw"])
        self.assertEqual(review_document(raw, language="en").text, raw)

    def test_protect_identifiers(self):
        raw = "请勿改变OpenAI、ChatGPT-4、User_Name、F1、3.14及https://a.b/LargeLanguageModel。"
        self.assertEqual(review_document(raw).text, raw)

    def test_brand_repetition(self):
        text = "使用DialogueMRC。对照DialogueMRC。MRC方法与MRC测试。"
        self.assertEqual(review_document(text).text, text)

    def test_repeated_document_evidence(self):
        raw = "这是一个大语言摸型。该模型用于测试。这个模型表现良好。"
        row = review_document(raw)
        self.assertEqual(row.text,raw.replace("摸","模"))
        self.assertEqual(row.readings[0].basis,"han-document")
        self.assertEqual(review_document(raw,use_document=False).text,raw)
        self.assertEqual(review_document("这是一个大语言摸型。").text,"这是一个大语言摸型。")

    def test_unambiguous_english_spacing(self):
        text = "研究Retrieval-AugmentedGeneration。"
        self.assertEqual(review_document(text).text, "研究Retrieval-Augmented Generation。")
        self.assertEqual(review_document("比较NLP和LLM。").text,"比较NLP和LLM。")

    def test_artificial_spaces_preserved(self):
        m=MaskProbe()
        r=review_document("机 嚣 学 习 可 以 改 善 效 率",mode="deep",chinese_model=m)
        self.assertEqual(r.text, "机 器 学 习 可 以 改 善 效 率")
        self.assertEqual(r.model_positions,len(m.calls))

    def test_protected_literal_cannot_feed_model(self):
        m=MaskProbe()
        raw="机嚣学习秘密内容机嚣学习"
        r=review_document(raw,mode="deep",chinese_model=m,protected_spans=[(4,8)])
        self.assertEqual(r.text[4:8],"秘密内容")
        self.assertTrue(m.calls)
        self.assertTrue(all("秘密" not in a+b+c for a,b,c in m.calls))
        phrase="请保留LargeLanguageModel原样"
        self.assertEqual(review_document(phrase,protected_spans=[(3,21)]).text,phrase)

    def test_high_confidence_and_protected_tokens(self):
        for opt in [dict(ocr_confidence=.98),dict(protected=True),dict(char_confidences=[.95,1,.8,.9])]:
            data=[[dict(raw="玑器学习",**opt)]]
            copy0=copy.deepcopy(data)
            self.assertEqual(review_document(data).blocks[0][0],"玑器学习")
            self.assertEqual(data,copy0)

    def test_budget(self):
        m=MaskProbe()
        text="机嚣学习可以改善效率。"*6
        self.assertEqual(review_document(text,mode="balanced",max_masks=0,chinese_model=m).model_positions,0)
        self.assertEqual(m.calls,[])
        r=review_document(text,mode="balanced",max_masks=1,chinese_model=m)
        self.assertLessEqual(r.model_positions,1)
        self.assertEqual(len(m.calls),r.model_positions)

    def test_no_implicit_download(self):
        with self.assertRaises(ValueError):
            review_document("中文",mode="balanced")
        with self.assertRaises(ValueError):
            review_document("中文",language="guess")
        with self.assertRaises(ValueError):
            review_document("中文",protected_spans=[(0,4)])
        with self.assertRaises(ValueError):
            review_document([[{"raw":"文本","ocr_confidence":98}]])

    def test_normal_english_still_works(self):
        self.assertEqual(review_document("temperature temperalure").text,"temperature temperature")

    def test_standalone_skill(self):
        cmd=[sys.executable,"-I","-B",str(SCRIPTS/"document.py"),"-","--language","mixed"]
        report=json.loads(subprocess.check_output(cmd,input="玑器学习使用LargeLanguageModel。".encode()))
        self.assertEqual(report['text'],"机器学习使用Large Language Model。")


if __name__=="__main__":
    unittest.main()
