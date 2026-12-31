"""Bounded table extraction and selective review at the public page interface."""
from pathlib import Path
from importlib.util import find_spec
import contextlib
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import ImageResult, OCRRouter, image_cli
from adaptive_ocr.html_table import _parse


def table(*rows):
    return "<table>" + "".join("<tr>"+s+"</tr>" for s in rows) + "</table>"


class StructuralTests(unittest.TestCase):
    def test_span_and_blank_cells(self):
        source = table('<th colspan="3">Measures</th>',
                       '<td rowspan="2">A</td><td>3.6</td><td>mV</td>',
                       '<td></td><td>%</td>')
        self.assertEqual(_parse(source), [["Measures", "", ""], ["A","3.6","mV"], ["","","%"]])

    def test_bad_layout_is_never_repaired_by_guessing(self):
        row = "<td>1</td><td>2</td>"
        for raw in (table(row), table(row,"<td>1</td>"),table(row,row)[:-1],
                    table(row,'<td rowspan="2">1</td><td>2</td>'),
                    table(row,'<td colspan="0">1</td><td>2</td>'),
                    table(row, '<td colspan=200>Sum</td>'),
                    table(row*33, row*33), table(*([row]*129)),
                    table('<td>A</td><td rowspan="2">B</td>', '<td colspan="2">X</td>')):
            with self.subTest(raw=raw[:60]), self.assertRaises(ValueError):
                _parse(raw)

    def test_non_table_text_is_not_silently_discarded(self):
        raw = table("<th>x</th><th>y</th>", "<td>3</td><td>4</td>")
        for example in ("Title\n"+raw, raw+" End", raw+raw, raw.replace("3","<b>3</b>"),
                        raw.replace("4","<script>text</script>"), raw.replace("3","<!--note-->"),
                        raw.replace("<table>",'<table onclick="other">'),raw.replace("3","&#10;"),
                        raw.replace("3","<table><tr><td>4</td></tr></table>")):
            with self.subTest(example=example), self.assertRaises(ValueError):
                _parse(example)

    def test_symbols_are_decoded_once(self):
        source = table("<td>&amp;lt;</td><td>&micro;A</td>", "<td>1.2 &plusmn; 0.1</td><td>&#x2212;9</td>")
        self.assertEqual(_parse(source), [["&lt;", "µA"], ["1.2 ± 0.1", "−9"]])


class Engine:
    def __init__(self, text, warning=False):
        self.text = text
        self.warning = warning

    def read(self, frame, *, mode):
        return ImageResult(self.text, self.text, None,
                           ("output-truncated",) if self.warning else (), None, self.warning)


@unittest.skipUnless(all(find_spec(x) for x in ("cv2", "PIL", "numpy")), "Image dependencies")
class SmartPageTests(unittest.TestCase):
    markup = ('<table class="bordered"><thead><tr><th colspan="2">Readings</th></tr></thead>'
              '<tbody><tr><td>Tank</td><td>−3.25 &deg;C</td></tr>'
              '<tr><td>Ice</td><td></td></tr></tbody></table>')

    def setUp(self):
        import numpy as np
        import cv2
        self.grid = np.full((142, 370, 3), 255, np.uint8)
        for y in (10,50,90,130):
            self.grid[y:y+2,10:360] = 92
        for x in (10,358):
            self.grid[10:132,x:x+2] = 92
        self.grid[50:132,180:182] = 92
        self.prose = np.full((70, 500, 3),255,np.uint8)
        cv2.putText(self.prose, 'An ordinary line of printed text', (8,42), cv2.FONT_HERSHEY_SIMPLEX, .72, (0,0,0), 1)

    def read(self, frame, text, smart=True, warning=False):
        with OCRRouter({"glm-ocr":Engine(text, warning)}) as r:
            return r.read_page(frame, smart=smart)

    def test_grid_preserves_fidelity_and_review(self):
        page = self.read(self.grid,self.markup)
        self.assertEqual(page.text,"Readings\t\nTank\t−3.25 °C\nIce\t")
        self.assertEqual(page.raw,self.markup)
        self.assertEqual(page.regions[0].result.text,self.markup)
        self.assertIn("html-table-preview",page.warnings)
        self.assertTrue(page.review_required)

    def test_preserve_source_code_or_missing_geometry(self):
        page = self.read(self.prose,self.markup)
        self.assertEqual(page.text,self.markup)
        self.assertIn("check-table-markup",page.warnings)
        page = self.read(self.grid,self.markup[:-6])
        self.assertIn("check-table-markup",page.warnings)
        self.assertEqual(page.text,self.markup[:-6])

    def test_full_mode_unchanged(self):
        page = self.read(self.grid,self.markup,False)
        self.assertEqual(page.text,self.markup)
        self.assertTrue(page.review_required)
        self.assertIn("single-region",page.warnings)

    def test_plain_block_is_informational(self):
        page = self.read(self.prose, "An ordinary line of printed text")
        self.assertEqual(page.decision,"single")
        self.assertEqual(page.warnings,())
        self.assertFalse(page.review_required)

    def test_missing_underscores_keep_single_block_review(self):
        import numpy as np
        for width, token, observed in ((8, "load_data", "load data"),
                                       (16, "__name__", "_name_")):
            frame = np.full((44, 320, 3), 255, np.uint8)
            for x in range(8, 310, 8):
                frame[8:22, x:x+4] = 0
            for x in ((80,) if width == 8 else (80, 144)):
                frame[8:22, x:x+width] = 255
                frame[24, x:x+width] = 0
            for image in (frame, 255 - frame):
                with self.subTest(token=token, background=image[0,0,0]):
                    text = "Please read the " + observed + " field."
                    engine = Engine(text)
                    with patch.object(engine, "read", wraps=engine.read) as call, \
                            OCRRouter({"paddle": engine}) as router:
                        page = router.read_page(image, smart=True)
                    self.assertEqual(call.call_count, 1)
                    self.assertEqual((page.raw, page.text), (text, text))
                    self.assertIn("check-underscore", page.warnings)
                    self.assertTrue(page.review_required)
                    complete = text.replace(observed, token)
                    self.assertFalse(self.read(image, complete).review_required)

    def test_midline_dash_and_detached_letter_base_do_not_trigger_review(self):
        import numpy as np
        frame = np.full((44, 320, 3), 255, np.uint8)
        frame[8:22, 8:310:8] = 0
        frame[8:22, 80:96] = 255
        frame[15, 80:94] = 0
        frame[24, 144:152] = 0
        page = self.read(frame, "Please read the user-defined field.")
        self.assertFalse(page.review_required)

    def test_retain_other_signals(self):
        for text in ("Trial contains 20 samples", "A result at −18 °C", "Missing bracket (left unfinished",
                     "Very short", "A literal command with <br>", "Read the value of x = y"):
            with self.subTest(text=text):
                self.assertTrue(self.read(self.prose,text).review_required)
        page = self.read(self.prose,"An ordinary line of printed text",warning=True)
        self.assertTrue(page.review_required)
        self.assertIn("check-region",page.warnings)

    def test_single_quotes_and_ambiguous_initials(self):
        for text, flag in (
            ("Use 'left' and 'right for these options.", "check-quote-pair"),
            ("Call the procedure 'START.", "check-quote-pair"),
            ("Use the l/O port here.", "check-lookalike"),
        ):
            with self.subTest(text=text):
                page = self.read(self.prose, text)
                self.assertIn(flag, page.warnings)
                self.assertTrue(page.review_required)
                self.assertEqual((page.raw, page.text), (text, text))
                self.assertNotIn(flag, self.read(self.prose, text, smart=False).warnings)
        for text in ("The students' files aren't here.", "Read 'don't' as one word.",
                     "Check 'send()' before calling it.", "Use open()'s default mode here.",
                     """The message said 'Use "text".'""",
                     "Wait 'til the next train.", "Use the I/O port here.",
                     "Open the local/OCR folder now."):
            with self.subTest(text=text):
                self.assertFalse(self.read(self.prose, text).review_required)

    def test_orphan_initial_needs_a_split_row(self):
        for text in ("Set the c\ncounter before use.", "They are f\nfast readers."):
            self.assertIn("check-line-fragment", self.read(self.prose, text).warnings)
        for text in ("Set the a\nalarm before use.", "Set the c\nvalue before use."):
            self.assertFalse(self.read(self.prose, text).review_required)

    def test_raised_marks_misread_as_letters(self):
        import numpy as np
        frame = np.full((40, 200, 3), 255, np.uint8)
        for x in (8, 39, 103, 140):
            frame[8:28, x:x+24] = 0
        frame[8:13, 72:74] = frame[8:13, 89:91] = 0
        frame[13:28, 78:86] = 0
        text = "Choose mode Ixl for writing."
        self.assertIn("check-quote-pair", self.read(frame, text).warnings)
        self.assertFalse(self.read(frame, "Choose mode 'x' for writing.").review_required)
        frame[8:28, 72:74] = frame[8:28, 89:91] = 0
        self.assertFalse(self.read(frame, text).review_required)

    def test_word_gap_requires_agreement_on_other_lines(self):
        import numpy as np
        frame = np.full((100, 240, 3), 255, np.uint8)
        for y in (8, 36, 64):
            for x in range(8, 210, 36):
                frame[y:y+20, x:x+28] = 0
        full = "Each line has six short words"
        short = "Each line has short words"
        text = "\n".join((full, short, full))
        for image in (frame, 255-frame):
            for strict in (False, True):
                engine = Engine(text)
                with patch.object(engine, "read", wraps=engine.read) as call, \
                        OCRRouter({"windows": engine}) as router:
                    page = router.read_page(image, smart=True, strict_review=strict)
                self.assertEqual(call.call_count, 1)
                self.assertEqual((page.raw, page.text), (text, text))
                self.assertIn("check-word-coverage", page.warnings)
                self.assertTrue(page.review_required)
        for lines in ((full, full, full), (short, short, full), (full, short)):
            self.assertFalse(self.read(frame, "\n".join(lines)).review_required)
        ambiguous = frame.copy()
        ambiguous[36:56, 18:21] = 255  # A gap one pixel below the cutoff.
        self.assertFalse(self.read(ambiguous, text).review_required)
        frame[36:56, 10:36] = 255  # A detached punctuation mark.
        self.assertFalse(self.read(frame, text).review_required)

    def test_json_escaped_columns_survive(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder)/"table.png"
            Image.fromarray(self.grid).save(image)
            args = ["image",str(image),"--engine","auto","--page","--smart",
                    "--server","local","--model-dir","local"]
            reader = OCRRouter({"glm-ocr":Engine(self.markup)})
            buf = io.TextIOWrapper(io.BytesIO(), encoding="utf8")
            with patch.object(sys,"argv",args), patch.object(OCRRouter,"from_local",return_value=reader), \
                    contextlib.redirect_stdout(buf):
                image_cli.main()
            result = json.loads(buf.buffer.getvalue())
            self.assertEqual(result["raw"],self.markup)
            self.assertTrue(result["text"].endswith("Ice\t"))
            self.assertTrue(result["review_required"])

    def test_strict_review_keeps_output_and_single_notice(self):
        with OCRRouter({"glm-ocr":Engine("An ordinary line of printed text")}) as r:
            light = r.read_page(self.prose, smart=True)
            strict = r.read_page(self.prose, smart=True, strict_review=True)
            self.assertRaises(ValueError,r.read_page,"missing.png",strict_review="yes")
        self.assertEqual(light.text, strict.text)
        self.assertFalse(light.review_required)
        self.assertTrue(strict.review_required)
        self.assertEqual(strict.warnings, ("single-region",))

    def test_strict_cli(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder)/"prose.png"
            Image.fromarray(self.prose).save(image)
            args = ["image",str(image),"--engine","auto","--page","--smart","--strict-review",
                    "--server","local","--model-dir","local"]
            reader = OCRRouter({"glm-ocr":Engine("An ordinary line of printed text")})
            buf = io.TextIOWrapper(io.BytesIO(), encoding="utf8")
            with patch.object(sys,"argv",args), patch.object(OCRRouter,"from_local",return_value=reader), \
                    contextlib.redirect_stdout(buf):
                image_cli.main()
            result = json.loads(buf.buffer.getvalue())
            self.assertTrue(result["review_required"])
            self.assertIn("single-region",result["warnings"])
