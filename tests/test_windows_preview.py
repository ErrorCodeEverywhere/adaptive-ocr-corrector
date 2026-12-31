"""Antialiasing, word geometry and feedback routing for Windows small print."""
from importlib.util import find_spec
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import OCR, OCRLine, OCRRouter, Pipeline, ProcessingHistory
from adaptive_ocr.adaptive import _classify, _desktop_input
from adaptive_ocr.engines import _Worker
from adaptive_ocr.processing import image_profile
from adaptive_ocr.windows_preview import _combine, _select, review_words


class WordGeometry(unittest.TestCase):
    def test_critical_forms_and_real_words_are_not_replaced(self):
        for first in ("10.5", "A0B2", "SSL", "bill", "net/host", "line_count",
                      "hello@example.com", "fileName", "£42", "7%"):
            self.assertEqual(_select([first]+["correct"]*4),first)
        self.assertEqual(_select(["","19","19","19","19"]), "")
        self.assertEqual(_select(["","example","","",""]), "")
        self.assertEqual(_select(["arqument","argument","argument","",""]), "argument")

    def test_observed_votes_recover_order_without_joining_unrelated_boxes(self):
        original=[("line",10,13,19,18),("First",0,4,8,9),("line",10,4,19,9),
                  ("Next",0,13,8,18)]
        self.assertEqual(_combine([original]*5),"First line\nNext line")
        self.assertEqual(_combine([[]]*5),"")
        joined=[("he1lo",0,4,16,9)]
        self.assertEqual(_combine([joined]+[[("hello",0,4,16,9)]]*4),"he1lo")

    def test_unconfirmed_single_word_needs_ink_and_a_long_run(self):
        self.assertEqual(_select(["","","word","",""],visible_gap=True),"")
        self.assertEqual(_select(["","reading","","",""],visible_gap=True),"reading")
        self.assertEqual(_select(["","sample1","","",""],visible_gap=True),"")


@unittest.skipUnless(all(find_spec(m) for m in ("numpy","cv2","PIL")), "Image extras")
class WindowsRecovery(unittest.TestCase):
    @staticmethod
    def bridged(lines=3):
        import numpy as np
        frame = np.full((42,320,3),255,np.uint8)
        for i in range(lines):
            y=8+i*8
            for x in range(10,308,8):
                frame[y:y+6,x:x+3]=[[100,137,167],[142,110,142],[167,137,100]]
            if i:
                frame[y-2:y,10:12]=165
        return frame

    def test_sticky_descenders_share_existing_short_text_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            history=ProcessingHistory(Path(tmp)/"selection.db",project="demo",reader="windows")
            for i in range(3):
                sample=self.bridged(1)
                sample[10,10]=i
                history.confirm(sample,baseline="bad",direct="bad",prepared="A line of verified sample text.",
                                reference="A line of verified sample text.")
            for n in (2,3):
                sample=self.bridged(n)
                self.assertEqual(_classify(sample,"auto"),("text",6.0,"joined-lines"))
                self.assertEqual(image_profile(sample),"1-9")
                self.assertEqual(history.choose(sample).method,"prepared")
                self.assertEqual(_classify(sample,"value")[0],"value")
                self.assertEqual(_classify(sample,"table")[0],"table")
            history.pause()
            self.assertEqual(history.choose(sample).method,"default")

    def test_tall_connected_letters_and_values_keep_original_height(self):
        import numpy as np
        frame=np.full((36,320,3),255,np.uint8)
        for x in range(8,300,8):
            frame[6:23,x:x+2]=140
            frame[6:10,x:x+5]=140
            frame[19:23,x:x+5]=140
        self.assertEqual(_classify(frame,"auto")[1],17)
        frame[:,100:]=255
        self.assertEqual(_classify(frame,"auto")[0],"value")
        self.assertIsNone(image_profile(frame))

    def test_failed_extra_view_keeps_primary_evidence(self):
        image = self.bridged()
        pixels,plan,restored = _desktop_input(image,6,details=True)
        lines = (OCRLine("Keep this reading",(40,40,250,65)),)
        class Backend:
            calls=0
            def windows_details(self, frame):
                self.calls+=1
                if self.calls>1:
                    raise RuntimeError("retry failed")
                return lines,lines
        result=review_words(Backend(),image,pixels,plan,restored)
        self.assertEqual(result.text,result.raw)
        self.assertEqual(result.lines,lines)
        self.assertIs(result.plan,plan)

    def test_same_engine_only_raw_unchanged_and_review_flagged(self):
        image=self.bridged()
        class Backend:
            backend="windows"
            calls=0
            def read_lines(self,frame):
                raise AssertionError("unexpected fallback")
            def windows_details(self,frame):
                self.calls+=1
                sx=(frame.shape[1]-64)/image.shape[1]
                sy=(frame.shape[0]-64)/image.shape[0]
                word="arqument" if self.calls==1 else "argument"
                lines=(OCRLine(word,(32,32,32+int(30*sx),32+int(6*sy))),)
                return lines,lines
        backend=Backend()
        with OCRRouter({"windows":OCR(backend)},strategy="adaptive") as router:
            r=Pipeline(router,correction=False).run(image)
        self.assertEqual(backend.calls,5)
        self.assertEqual((r.raw,r.text),("arqument","argument"))
        self.assertIn("windows-word-preview",r.warnings)
        self.assertTrue(r.review_required)

    def test_word_response_must_fit_image(self):
        w=_Worker([],backend="windows")
        with patch.object(w,"_request",return_value=[dict(text="hi",box=[1,1,5,5],
                                                           words=[["hi",1,1,500,5]])]):
            self.assertRaises(ValueError,w.windows_details,self.bridged())

    def test_missing_review_filter_returns_first_pass(self):
        image=self.bridged()
        pixels,plan,restored=_desktop_input(image,6,details=True)
        class Backend:
            def windows_details(self,frame):
                lines=(OCRLine("hello",(32,32,60,55)),)
                return lines,lines
        with patch("adaptive_ocr.stroke_filter.restore",side_effect=FileNotFoundError):
            result=review_words(Backend(),image,pixels,plan,restored)
        self.assertEqual(result.text,"hello")
        self.assertEqual(result.warnings,())
