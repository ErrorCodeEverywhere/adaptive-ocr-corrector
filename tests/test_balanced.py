"""Offline routing tests. Models, inputs and budgets are per call."""
from pathlib import Path
import json
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "ocr-context-corrector" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import review_document


class Probe:
    known = frozenset(("sample", "the", "is", "very", "clear", "this", "text"))

    def __init__(self):
        self.prompts = []

    def predict(self, left, right):
        self.prompts.append((left,right))
        return [("sample", .9)]


def sentence(confidence=.1):
    return [{"raw":"the"}, {"raw":"sampxe","ocr_confidence":confidence},
            {"raw":"is"}, {"raw":"very"}, {"raw":"clear","end":True}]


class Balanced(unittest.TestCase):
    def test_legacy_default_and_explicit_modes(self):
        model = Probe()
        self.assertEqual(review_document("clean text").mode,"light")
        self.assertEqual(review_document([sentence()],predictor=model).mode,"deep")
        model.prompts.clear()
        self.assertEqual(review_document([sentence()],mode="light",predictor=model).model_positions,0)
        self.assertEqual(model.prompts,[])

    def test_cap_and_zero_budget(self):
        blocks = [sentence() for _ in range(10)]
        model = Probe()
        for budget, expected in [(None,2),(0,0),(1,1),(4,4)]:
            model.prompts.clear()
            result = review_document(blocks, predictor=model, mode="balanced", max_masks=budget)
            self.assertEqual(result.model_positions, expected)
            self.assertEqual(len(model.prompts), expected)
            self.assertEqual(sum(r.text == "sample" for r in result.readings), expected)
        self.assertEqual(review_document(blocks,mode="balanced",predictor=model,max_masks=0).readings,
                         review_document(blocks).readings)

    def test_no_protected_context_crossing(self):
        items = [{"raw":"confidential","protected":True}] + sentence() + [{"raw":"X42"}] + sentence()
        model = Probe()
        report = review_document([items], mode="balanced", predictor=model, max_masks=2)
        self.assertEqual(report.readings[0].status,"protected")
        self.assertEqual(report.readings[6].status,"protected")
        self.assertEqual(model.prompts, [(["the"], ["is","very","clear"])] * 2)
        self.assertEqual([i for i,r in enumerate(report.readings) if r.text=="sample"],[2,8])

    def test_avoid_model_when_already_resolved(self):
        model = Probe()
        data = [sentence(.99),[{"raw":"sample"}],sentence()]
        report = review_document(data, mode="balanced", predictor=model)
        self.assertEqual(report.readings[1].text,"sampxe")
        self.assertEqual(report.readings[7].text,"sample")
        self.assertEqual(report.readings[7].basis,"document")
        self.assertEqual(model.prompts,[])

    def test_abstain_on_very_short_context(self):
        model = Probe()
        report = review_document([sentence()[:3]], mode="balanced", predictor=model)
        self.assertEqual(report.model_positions,0)
        self.assertEqual(report.readings[1].raw,report.readings[1].text)

    def test_repeated_calls_and_alias_protection(self):
        model = Probe()
        a = review_document([sentence()], mode="balanced", predictor=model)
        b = review_document([sentence()], mode="balanced", predictor=model)
        self.assertEqual(a,b)
        self.assertEqual(a.model_positions,1)
        self.assertEqual(a.blocks[0][1],"sample")
        self.assertEqual(a.readings[1].raw,"sampxe")

    def test_default_absolute_limit(self):
        model=Probe()
        result=review_document([sentence() for _ in range(1100)],mode="balanced",predictor=model)
        self.assertEqual(result.model_positions,128)

    def test_input_validation(self):
        for args in [dict(mode="mistake"),dict(mode="balanced"),dict(mode="deep"),
                     dict(mode="light",max_masks=1),dict(mode="balanced",predictor=Probe(),max_masks=-1),
                     dict(mode="balanced",predictor=Probe(),max_masks=True)]:
            with self.assertRaises(ValueError):
                review_document("test",**args)

    def test_cli_modes(self):
        cmd=[sys.executable,"-I","-B",str(SCRIPTS/"document.py"),"-","--mode"]
        r=subprocess.run(cmd+["balanced"],input=b"text",capture_output=True)
        self.assertNotEqual(r.returncode,0)
        self.assertIn(b"--model",r.stderr)
        payload=json.loads(subprocess.check_output(cmd+["light"],input=b"text"))
        self.assertEqual((payload["mode"],payload["model_positions"]),("light",0))


if __name__ == "__main__":
    unittest.main()
