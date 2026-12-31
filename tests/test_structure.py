"""Page grouping, crop budgets, and ambiguous text should be testable offline."""
from pathlib import Path
import json
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import OCRLine, paddle_lines, review_page


def line(s, x, y, width=46, score=.98):
    return OCRLine(s, (x,y,x+width,y+10), score)


class StructureTests(unittest.TestCase):
    def setUp(self):
        self.table = paddle_lines(json.loads((ROOT/"examples/page.json").read_text("utf8")))
        self.prose = [line("This sentence is in column "+str(x), x, y, 110)
                      for y in [1, 18, 36] for x in [1, 130]]

    def test_auto_columns(self):
        result = review_page(self.prose)
        self.assertEqual(result.kind, "columns")
        self.assertEqual(result.order, ((0,), (2,), (4,), (1,), (3,), (5,)))
        self.assertEqual(result.raw, "\n".join(x.text for x in self.prose))

    def test_irregular_columns(self):
        result = review_page([line("a",0,1), line("b",79,2), line("c",0,20)],
                             kind="columns", dividers=[70])
        self.assertEqual(result.text, "a\nc\nb")

    def test_three_columns(self):
        r = review_page([line("C", 160, 0), line("B", 80, 0), line("A", 0, 0)],
                        kind="columns", dividers=[60,140])
        self.assertEqual(r.text, "A\nB\nC")

    def test_ambiguous_columns_are_reported(self):
        r = review_page([line("first",1,1)], kind="columns")
        self.assertIn("unresolved-divider", r.flags)
        self.assertEqual(r.text, "first")
        self.assertIn("crossing-box", review_page([line("two blocks",0,1)],
                       kind="columns", dividers=[20]).flags)

    def test_auto_table(self):
        r = review_page(self.table)
        self.assertEqual(r.kind, "table")
        self.assertEqual(r.cells[1], ("Length","","cm"))
        self.assertEqual(r.cells[2], ("Time","12","s"))
        self.assertEqual(r.text.splitlines()[1], "Length\t\tcm")

    def test_border_padding(self):
        r = review_page([line("A",1,1),line("B",59,1)],kind="table",dividers=[60])
        self.assertEqual(r.cells, (("A","B"),))
        self.assertNotIn("crossing-box", r.flags)

    def test_split_words_in_cell(self):
        r = review_page([line("first",1,1,18),line("name",24,1,20),line("last",79,1)],
                        kind="table",dividers=[60])
        self.assertEqual(r.cells, (("first name","last"),))

    def test_no_table_or_column_wide_retries(self):
        calls = []
        for values in (self.prose, self.table):
            r = review_page(values, retry=calls.append, bands=[(0,100,250,112)], mode="full")
            self.assertFalse(r.decisions)
        self.assertEqual(calls, [])

    def test_code_spacing(self):
        lines = [line("def call():",4,0), line("if value:",24,14),
                 line("return value",44,28), line("return 0",24,42)]
        r = review_page(lines, character_width=5)
        self.assertEqual(r.kind, "code")
        self.assertEqual(r.text, "\n".join(["def call():", "    if value:", "        return value", "    return 0"]))

    def test_code_literals_and_operators(self):
        words = ["a ＝ 1","b • 2","for • i in seq:", "print('：')", "# （comment）","x - y"]
        r = review_page([line(w,0,i*12) for i,w in enumerate(words)],kind="code")
        self.assertEqual(r.text.splitlines(), ["a = 1","b = 2","for i in seq:",*words[3:]])
        self.assertIn("ambiguous-operator-5", r.flags)

    def test_protected_code(self):
        r = review_page([line("a ＝ 1",1,1)],kind="code",protected_boxes=[(0,0,50,14)])
        self.assertEqual(r.raw, r.text)

    def test_chinese_weak_lines_have_a_cap(self):
        lines = [line("我们使用机嚣学习",0,13*i,70,.78) for i in range(3)]
        calls = []
        def retry(q):
            calls.append(q)
            return "我们使用机器学习",.97
        r = review_page(lines, bands=[x.box for x in lines], retry=retry)
        self.assertEqual(len(calls),2)
        self.assertEqual(r.text.count("机器"),2)

    def test_high_resolution_and_high_scores_skip(self):
        for x in [line("我们使用机嚣学习",0,0),OCRLine("我们使用机嚣学习",(0,0,140,28),.7)]:
            calls = []
            r = review_page([x], bands=[x.box], retry=calls.append)
            self.assertEqual(r.text, x.text)
            self.assertFalse(calls)

    def test_partial_han_suggestion_preserves_codes(self):
        x = line("我们使用机嚣学习配合版本1",0,0,120,.75)
        r = review_page([x], bands=[x.box], retry=lambda _:("我们使用机器学习配合版本2",.90))
        self.assertEqual(r.text,"我们使用机器学习配合版本1")
        self.assertIn("partial-han-0",r.flags)
        self.assertEqual(r.decisions[0].candidate,"我们使用机器学习配合版本2")

    def test_strict_budget_and_precedence(self):
        x = line("我们使用机嚣学习",0,0,100,.7)
        calls = []
        def retry(q):
            calls.append(q.reason)
            return "new data",.99
        r = review_page([x], bands=[x.box,(1,20,90,30)], retry=retry)
        self.assertEqual(calls, ["missing"])
        self.assertTrue(r.text.endswith("new data"))
        self.assertFalse(review_page([], bands=[x.box],retry=retry,mode="off").text)
        self.assertEqual(len(calls),1)

    def test_error_and_protection(self):
        def bad(_):
            raise RuntimeError("private notes")
        r = review_page([],bands=[(0,0,90,10)],retry=bad)
        self.assertEqual(r.decisions[0].status,"failed")
        self.assertNotIn("private",repr(r))
        self.assertFalse(review_page([],bands=[(0,0,90,10)],retry=bad,
                                     protected_boxes=[(3,1,12,9)]).decisions)

    def test_options(self):
        for opts in [dict(kind="page"),dict(mode="quick"),dict(dividers=[1]),
                     dict(kind="table",dividers=[3,2]),dict(character_width=0),
                     dict(max_retries=True),dict(bands=[(1,2,3,5),(1,3,4,6)])]:
            with self.assertRaises(ValueError):
                review_page(self.table,**opts)

    def test_fragment_recovery_is_explicit_and_marked(self):
        band = (0, 0, 290, 10)
        fragment = line("中", 110, 0, 12, .45)
        replacement = "读取整个文件之后再关闭数据连接"
        def run(s, mode):
            return review_page([s], bands=[band], retry=lambda _: (replacement,.97), mode=mode)
        self.assertEqual(run(fragment, "auto").text, "中")
        self.assertEqual(run(fragment, "recover").text, replacement)
        self.assertIn("verify-fragment-0", run(fragment, "recover").flags)
        for s in [line("中1",110,0,13,.45),line("中",110,0,12,.95)]:
            self.assertEqual(run(s, "recover").text, s.text)

    def test_reading_original_indices_are_unique(self):
        for case in (self.table, self.prose):
            positions = [i for row in review_page(case).order for i in row]
            self.assertEqual(sorted(positions),list(range(len(case))))

    def test_cli(self):
        args=[sys.executable,"-I","-B",str(SCRIPTS/"layout.py"),str(ROOT/"examples/page.json"),
              "--kind","table","--divider","70","--divider","140"]
        self.assertEqual(json.loads(subprocess.check_output(args))["cells"][1],["Length","","cm"])


if __name__=="__main__":
    unittest.main()
