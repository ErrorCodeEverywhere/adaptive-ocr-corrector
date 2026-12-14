"""Active review never uses a proposed value as its own label."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/'skills/ocr-context-corrector/scripts'
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import ProjectContext, ReviewItem


class ActiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.db = self.folder/'test.sqlite'
        self.model = ProjectContext('docs', self.db, engine='one')
        self.addCleanup(self.model.close)
        self.rows = json.loads((ROOT/'examples/active.json').read_text('utf8'))

    def queue(self, **kwargs):
        return self.model.select_reviews(self.rows, **kwargs)

    def test_priority_and_offsets(self):
        first, second = self.queue()
        self.assertIsInstance(first, ReviewItem)
        self.assertEqual((first.raw, first.documents, first.occurrences), ('enpty', 2, 2))
        self.assertEqual(self.rows[0]['text'][first.start:first.end], first.raw)
        self.assertIn('repeated', first.reasons)
        self.assertIn('shared-confusion', second.reasons)
        self.assertEqual(self.queue(limit=1), (first,))
        self.assertEqual(self.queue(limit=0), ())
        self.assertEqual(self.queue(), self.model.select_reviews(reversed(self.rows)))
        self.assertEqual(self.model.describe()['confirmed'], 0)

    def test_one_document_and_retry(self):
        first, = self.model.select_reviews([dict(id='a', text='enpty enpty')])
        self.assertEqual((first.documents, first.occurrences), (1, 2))
        for _ in range(2):
            self.assertEqual(self.model.confirm(first, 'empty', source='image'), first.id)
        self.assertEqual(self.model.describe()['confirmed'], 1)
        self.assertNotIn(first.raw, [x.raw for x in self.queue()])
        with self.assertRaises(ValueError):
            self.model.confirm(first, first.raw, source='user')
        self.model.retract(first.id)
        self.assertIn(first.raw, [x.raw for x in self.queue()])
        self.assertEqual(self.model.confirm(first, first.raw, source='user'), first.id)

    def test_concurrent_review(self):
        item = self.queue()[0]
        with ProjectContext('docs', self.db, engine='one') as second:
            self.assertEqual(second.select_reviews(self.rows)[0], item)
            self.model.confirm(item, item.raw, source='user')
            with self.assertRaises(ValueError):
                second.confirm(item, 'empty', source='image')
            self.assertEqual(second.describe()['confirmed'], 1)
            self.assertNotIn(item, second.select_reviews(self.rows))
            self.assertFalse(second.review('The folder is enpty', active_transfer=True).edits)

    def test_foreign_keys_and_modified_inputs(self):
        item = self.queue()[0]
        for project, engine in [('docs', 'two'), ('second', 'one'), ('docs', None)]:
            with ProjectContext(project, self.db, engine=engine) as other:
                with self.assertRaises(ValueError):
                    other.confirm(item, 'empty', source='image')
        for bad in [replace(item, raw='wrong'), replace(item, start=0),
                    replace(item, cues=('unrelated',)), replace(item, id='fake')]:
            with self.assertRaises(ValueError):
                self.model.confirm(bad, 'empty', source='image')
        self.assertEqual(self.model.describe()['confirmed'], 0)

    def test_negative_confirmation(self):
        (self.folder/'catalog.json').write_text('{"district":["Aetherion"]}', encoding='utf8')
        self.model.refresh(self.folder)
        text = 'district Aetherlon'
        item, = self.model.select_reviews([dict(id='field', text=text)])
        self.assertEqual(item.proposed, 'Aetherion')
        key = self.model.confirm(item, item.raw, source='user')
        self.assertEqual(self.model.review(text, active_transfer=True).text, text)
        self.model.retract(key)
        self.assertEqual(self.model.review(text).text, 'district Aetherion')

    def test_transfer_and_withdrawal(self):
        first, second = self.queue()
        self.model.confirm(first, 'empty', source='user')
        text = 'Review the sanples'
        self.assertFalse(self.model.review(text, active_transfer=True).edits)
        key = self.model.confirm(second, 'damaged', source='image')
        self.assertFalse(self.model.review(text).edits)
        edit, = self.model.review(text, active_transfer=True).edits
        self.assertEqual((edit.basis, edit.text), ('verified-transfer', 'samples'))
        self.assertFalse(self.model.review('sun name Sanples X_sanples', active_transfer=True).edits)
        self.assertFalse(self.model.review(text, active_transfer=True, protected_spans=[(11,18)]).edits)
        self.model.retract(key)
        self.assertFalse(self.model.review(text, active_transfer=True).edits)

    def test_one_label_does_not_teach_a_pattern(self):
        item = self.queue()[0]
        self.model.confirm(item, 'empty', source='user')
        self.model.learn('enpty', 'empty', source='image', cues=['another'])
        self.assertEqual(self.model.review('enpty', active_transfer=True).text, 'empty')
        self.assertFalse(self.model.review('sanples', active_transfer=True).edits)

    def test_python_names_survive_visual_transfer(self):
        for raw, actual in [('cncoding', 'encoding'), ('ignorc', 'ignore')]:
            self.model.learn(raw, actual, source='image', cues=['config'])
        text = 'list 或 dict 对象'
        self.assertEqual(self.model.review(text, active_transfer=True).text, text)
        self.assertEqual(self.model.review('timcout', active_transfer=True).text, 'timeout')

    def test_han_feedback(self):
        rows = [dict(id='a', text='文什'), dict(id='b', text='文什')]
        item, = self.model.select_reviews(rows)
        key = self.model.confirm(item, '文件', source='image')
        self.assertEqual(self.model.review('文什', active_transfer=True).text, '文件')
        self.model.retract(key)
        self.assertEqual(self.model.select_reviews(rows), (item,))

    def test_protected_fields(self):
        text = 'Private enpty X_danaged abc/sanples test@danaged.org enpty4'
        item, = self.model.select_reviews([dict(id='one', text=text, protected_spans=[[0,7]])])
        self.assertEqual(item.raw, 'enpty')
        self.assertNotIn('private', item.cues)
        self.assertEqual(item.occurrences, 1)
        for value in ['path/file', 'private@here', 'X_key', 'code7', '', '文件', None]:
            with self.assertRaises(ValueError):
                self.model.confirm(item, value, source='user')
        with self.assertRaises(ValueError):
            self.model.confirm(item, 'empty', source='prediction')
        self.assertEqual(self.model.describe()['confirmed'], 0)

    def test_bad_inputs(self):
        for rows in [self.rows*2, [{}], [dict(id='x', text=1)], [dict(id='x', text='', actual='bad')],
                     [dict(id='x', text='bad', protected_spans=[[0,10]])]]:
            with self.assertRaises(ValueError):
                self.model.select_reviews(rows)
        for bad in [True, -1, '3']:
            with self.assertRaises(ValueError):
                self.queue(limit=bad)
        with self.assertRaises(ValueError):
            self.model.review('list', active_transfer='no')

    def test_cli_confirm_and_retract(self):
        args = [sys.executable, '-I', '-B', str(SCRIPTS/'active.py'), '--project', 'docs',
                '--engine', 'one', '--db', str(self.db)]
        file = str(ROOT/'examples/active.json')
        item = self.queue()[0]
        wrong = subprocess.run(args + [file, '--confirm', item.id], capture_output=True)
        self.assertNotEqual(wrong.returncode, 0)
        self.assertEqual(self.model.describe()['confirmed'], 0)
        out = subprocess.check_output(args + [file, '--confirm', item.id, '--actual', 'empty',
                                              '--verified-by', 'user'])
        self.assertEqual(json.loads(out), {'confirmed': item.id})
        self.assertEqual(self.model.describe()['confirmed'], 1)
        self.assertNotIn(item, self.queue())
        out = subprocess.check_output(args + ['--retract', item.id])
        self.assertEqual(json.loads(out), {'retracted': item.id})
        self.assertEqual(self.queue()[0], item)

    def test_cli_no_database(self):
        args = [sys.executable, '-I', '-B', str(SCRIPTS/'active.py'), '-', '--project', 'demo', '--limit', '1']
        before = set(self.folder.iterdir())
        row, = json.loads(subprocess.check_output(args, cwd=self.folder, input=json.dumps(self.rows).encode()))
        self.assertEqual(row['raw'], 'enpty')
        self.assertEqual(before, set(self.folder.iterdir()))


if __name__ == '__main__':
    unittest.main()
