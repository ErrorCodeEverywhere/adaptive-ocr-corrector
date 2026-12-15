"""Exercise title-aware columns and reversible grid previews through the page API."""
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/ocr-context-corrector/scripts'))
from adaptive_ocr import ImageResult, OCRRouter


class Reader:
    def __init__(self, *answers):
        self.answers = iter(answers)

    def read(self, frame, *, mode):
        s = next(self.answers)
        return ImageResult(s, s, None, (), None, False)


@unittest.skipUnless(all(find_spec(x) for x in ("cv2", "PIL", "numpy")), "Image dependencies")
class PageFidelityTests(unittest.TestCase):
    source = "| Sensor | Value |\n| :--- | ---: |\n| A | −0.75 ± 0.3 °C |\n| B | 5 × 10 µA |"

    def setUp(self):
        import numpy as np
        self.frame = np.full((212, 600, 3), 255, np.uint8)

    def line(self, x, y, width):
        for i in range(x, x + width, 8):
            self.frame[y:y+11, i:i+5] = 0

    def grid(self):
        for y in [30, 80, 130, 180]:
            self.frame[y:y+2, 30:570] = 90
        for x in [30, 272, 568]:
            self.frame[30:182, x:x+2] = 90

    def read(self, *seq, **options):
        with OCRRouter({"glm-ocr": Reader(*seq)}) as router:
            return router.read_page(self.frame, **options)

    def columns(self):
        self.line(14, 9, 450)
        for x in (15, 315):
            for y in (53, 73, 93, 113):
                self.line(x, y, 270)
            self.line(x, 162, 154)

    def test_left_tail_before_right_body(self):
        self.columns()
        parts = ["Title", "Left", "Left end", "Right", "Right end"]
        page = self.read(*parts, smart=True)
        self.assertEqual(page.text, "\n\n".join(parts))
        self.assertLess(page.regions[2].box[2], page.regions[3].box[0])
        self.assertGreater(page.regions[2].box[1], page.regions[3].box[1])

    def test_dark_title(self):
        self.columns()
        self.frame = 255 - self.frame
        page = self.read("Header", "a", "b", "c", "d", smart=True)
        self.assertEqual(page.text.split(), ["Header", "a", "b", "c", "d"])

    def test_budget_still_wins(self):
        self.columns()
        page = self.read("Keep whole", smart=True, max_regions=3)
        self.assertEqual(page.decision, "region-budget")
        self.assertTrue(page.review_required)
        self.assertEqual(page.text, "Keep whole")

    def test_preview_retains_symbols_and_raw(self):
        self.grid()
        page = self.read(self.source, smart=True)
        self.assertEqual(page.text, "Sensor\tValue\nA\t−0.75 ± 0.3 °C\nB\t5 × 10 µA")
        self.assertEqual(page.raw, self.source)
        self.assertEqual(page.regions[0].result.text, self.source)
        self.assertIn("table-format-preview", page.warnings)
        self.assertTrue(page.review_required)

    def test_plain_page_unchanged(self):
        self.grid()
        self.assertEqual(self.read(self.source).text, self.source)

    def test_literal_pipes_without_grid(self):
        self.line(22, 14, 300)
        page = self.read(self.source, smart=True)
        self.assertEqual(page.text, self.source)
        self.assertIn("check-table-markup", page.warnings)

    def test_inconsistent_geometry(self):
        self.grid()
        self.frame[30:182, 272:274] = 255
        self.assertEqual(self.read(self.source, smart=True).text, self.source)

    def test_protected_literal_examples(self):
        self.grid()
        for source in ["\x60\x60\x60\n"+self.source+"\n\x60\x60\x60",
                       self.source.replace("Sensor", r"Name \| ID"),
                       self.source.replace("| A |", "| A | B |"),
                       self.source.replace("---:", "--")]:
            with self.subTest(source=source):
                self.assertEqual(self.read(source, smart=True).text, source)

    def test_whole_page_keeps_surrounding_prose(self):
        self.grid()
        self.line(25, 5, 220)
        self.line(30, 198, 210)
        source = "A | B\r\n\r\n" + self.source.replace("\n", "\r\n") + "\r\n\r\nEnd −3%"
        page = self.read(source, smart=True)
        self.assertEqual(page.decision, "whole")
        self.assertTrue(page.text.startswith("A | B\r\n\r\nSensor\tValue\r\n"))
        self.assertTrue(page.text.endswith("\r\n\r\nEnd −3%"))

    def test_numeric_dashes_flagged_without_rewriting(self):
        self.line(14, 10, 300)
        for value in ("-6.25 mV", "–6.25 mV", "Reading = -.5 V", "— 7 °C"):
            page = self.read(value, smart=True)
            self.assertEqual(page.text, value)
            self.assertEqual(page.raw, value)
            self.assertIn("check-numeric-dash", page.warnings)
            self.assertTrue(page.review_required)

    def test_range_date_and_minus_are_not_suspect_dashes(self):
        self.line(14, 10, 300)
        page = self.read("2025-02-01, 1–4 mA, −6.25 mV", smart=True)
        self.assertNotIn("check-numeric-dash", page.warnings)

    def test_confirmed_grid_converts_complete_formula_cells_only(self):
        self.grid()
        source = "| Item | Reading |\n| --- | --- |\n| A | $3.2 \\text{ m}^{2}$ |\n| B | $x \\leq 12$ |"
        page = self.read(source, smart=True)
        self.assertIn("3.2 m²", page.text)
        self.assertIn("x ≤ 12", page.text)
        self.assertEqual(page.raw, source)
        self.assertIn("math-cell-preview", page.warnings)

    def test_no_math_rewrite_in_code_or_partial_expression(self):
        self.grid()
        source = "| Item | Reading |\n| --- | --- |\n| A | $3 \\pm 1$ |\n| B | $6 \\times 4$ |"
        page = self.read(source, smart=True)
        self.assertIn("3 ± 1", page.text)
        self.assertIn("6 × 4", page.text)
        for example in (source.replace("Item", "LaTeX"),
                        source.replace("6 \\times 4", "6 \\times 4 + y")):
            page = self.read(example, smart=True)
            self.assertNotIn("math-cell-preview", page.warnings)
            self.assertIn("$3 \\pm 1$", page.text)

    def test_no_pipe_math_requires_matching_grid(self):
        self.grid()
        source = "Part Size\nA $5 \\text{ cm}^2$\nB $7 \\text{ cm}^2$"
        page = self.read(source, smart=True)
        self.assertEqual(page.text, "Part Size\nA 5 cm²\nB 7 cm²")
        self.assertIn("math-cell-preview", page.warnings)
        self.assertEqual(source, page.raw)
        self.frame[:] = 255
        self.line(10, 10, 356)
        self.assertEqual(source, self.read(source, smart=True).text)

    def test_degrees_and_source_guard(self):
        self.grid()
        source = "Part Reading\nA $-12.2 \\, \\mathrm{^\\circ C}$\nB $7.5 \\pm 1.2 \\, \\mathrm{^\\circ C}$"
        page = self.read(source, smart=True)
        self.assertEqual(page.text, "Part Reading\nA -12.2 °C\nB 7.5 ± 1.2 °C")
        self.assertIn("check-numeric-dash", page.warnings)
        example = "Literal source\n" + source
        self.assertEqual(self.read(example, smart=True).text, example)

    def test_last_row_can_be_plain(self):
        import numpy as np
        self.frame = np.full((260, 600, 3), 255, np.uint8)
        self.grid()
        self.frame[230:232, 30:570] = 90
        for x in [30, 272, 568]:
            self.frame[180:232, x:x+2] = 90
        source = "Part Size\nA $5 \\text{ cm}^2$\nB $7 \\text{ cm}^2$\nC 3-5 mm"
        page = self.read(source, smart=True)
        self.assertEqual(page.text, "Part Size\nA 5 cm²\nB 7 cm²\nC 3-5 mm")
        self.assertEqual(page.raw, source)
