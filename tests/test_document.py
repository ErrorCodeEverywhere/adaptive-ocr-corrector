"""Public API and standalone Skill, starting without feedback or vocabulary."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import review_document


class DocumentTests(unittest.TestCase):
    def test_recovers_visual_confusions(self):
        raw = "The thermal conductivity of copper is high.\nThe therrnal conductivily was measured."
        self.assertEqual(review_document(raw, use_document=False).text, raw)
        result = review_document(raw)
        self.assertEqual(result.text, raw.replace("therrnal conductivily","thermal conductivity"))
        edits = [r for r in result.readings if r.basis == "document"]
        self.assertEqual([r.raw for r in edits], ["therrnal","conductivily"])
        self.assertEqual(edits[0].evidence["source_indices"], [1])

    def test_two_pass_and_no_leakage(self):
        typo = "The temperalure rose."
        self.assertEqual(review_document(typo+"\n\nTemperature changes.").text,
                         "The temperature rose.\n\nTemperature changes.")
        self.assertEqual(review_document(typo).text, typo)

    def test_protected_text_neither_teaches_nor_changes(self):
        text = "temperature temperalure"
        for start,end in ((0,11),(12,len(text))):
            self.assertEqual(review_document(text, protected_spans=[(start,end)]).text, text)
        text = "temperature temperalure42 folder\\temperalure user@temperalure"
        self.assertEqual(review_document(text).text,text)

    def test_confidence_veto(self):
        for field in (dict(ocr_confidence=.96),dict(char_confidences=[1.0]*11)):
            sample = [[dict(raw="temperature")],[dict(raw="temperalure",**field)]]
            self.assertEqual(review_document(sample).readings[-1].text, "temperalure")

    def test_weak_support_cannot_teach(self):
        data = [[dict(raw="temperature",ocr_confidence=.2), dict(raw="temperalure")]]
        original = copy.deepcopy(data)
        self.assertEqual(review_document(data).readings[1].text, "temperalure")
        self.assertEqual(data, original)

    def test_consensus_needs_distinct_contexts(self):
        phrase="zorbital sensor."
        typo="The zorbitalx sensor."
        self.assertEqual(review_document(phrase+" "+phrase+" "+typo).text, phrase+" "+phrase+" "+typo)
        evidence="zorbital sensor. A zorbital sensor works. "
        self.assertEqual(review_document(evidence+typo).text, evidence+"The zorbital sensor.")

    def test_suggestions_do_not_teach(self):
        text = "temperature temperalure temperaluxe"
        self.assertEqual(review_document(text).text, "temperature temperature temperaluxe")

    def test_known_words_and_morphology(self):
        for raw in ["minimal minimal minima", "iterative iterative iterating", "large large urge",
                    "enforced enforced unenforced", "better better wetter"]:
            self.assertEqual(review_document(raw).text,raw)

    def test_high_frequency_is_not_enough(self):
        text = ("Biodiversity and climate. Soil biodiversity varies. "
                "Sample biodiversity in water. Compare biodiversity here. "
                "The list includes geodiversity.")
        self.assertEqual(review_document(text).text,text)

    def test_missing_space_does_not_drop_a_word(self):
        text="Quantum energy. A quantum state. The persistence ofquantum coherence."
        self.assertEqual(review_document(text).text,text.replace("ofquantum","of quantum"))

    def test_punctuation_preserved_with_line_wrap(self):
        text="The land-\r\nscape! Weather: temperature. (Temperalure), next."
        self.assertEqual(review_document(text).text,"The landscape! Weather: temperature. (Temperature), next.")

    def test_empty_inputs(self):
        for text in ["","   ","!!!","42: 3.14","\r\n"]:
            self.assertEqual(review_document(text).text,text)
        self.assertEqual(review_document([]).blocks,())

    def test_bad_input(self):
        for data in ([[{"raw":"x", "ocr_confidence":88}]],[[{"raw":"x","protected":1}]], {"text":"abc"}):
            with self.assertRaises(ValueError):
                review_document(data)
        with self.assertRaises(ValueError):
            review_document("A", use_document=1)

    def test_no_disk_profile(self):
        import sqlite3
        calls=[]
        original=sqlite3.connect
        def connect(path,*args,**kwargs):
            calls.append(path)
            return original(path,*args,**kwargs)
        with patch("sqlite3.connect",connect):
            review_document("Temperature and temperalure.")
        self.assertEqual(calls,[":memory:"])

    def test_skill_cli(self):
        with tempfile.TemporaryDirectory() as d:
            cmd=[sys.executable,"-I","-B",str(SCRIPTS/"document.py"),"-"]
            def run(data,flags):
                return json.loads(subprocess.check_output(cmd+flags,input=data.encode(),cwd=d))
            self.assertEqual(run("temperature temperalure",[])["text"],"temperature temperature")
            self.assertEqual(run("temperature temperalure",["--no-document"])["text"],"temperature temperalure")
            self.assertEqual(run('[[{"raw":"temperature"}],[{"raw":"temperalure"}]]',["--blocks"])["blocks"][-1],["temperature"])
            self.assertEqual(list(Path(d).iterdir()),[])


if __name__=="__main__":
    unittest.main()
