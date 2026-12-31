"""Behavioral checks on unseen target words. No saved project data or network."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
from wizard import Session
from adaptive_ocr import Corrector


class PatternTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / 'learning.sqlite3'
        self.o = self.enter('catalog', closed_catalog=True)

    def enter(self, name, **options):
        obj = Corrector(name, self.path, **options)
        self.addCleanup(obj.close)
        return obj

    def teach(self, raw="Quilbrook", target="Quillbrook", cue="registry"):
        return self.o.learn(raw, target, cues=[cue], source="user")

    def trial(self, word="Wilowbrook", cue="registry", **opts):
        return self.o.correct(word, context=cue, **opts)

    def test_english_no_terms(self):
        self.assertEqual(self.trial('speling').text, 'speling')
        label = self.teach()
        hit = self.trial('speling')
        self.assertEqual((hit.text, hit.basis, hit.confidence), ('spelling', 'cross-word', 'medium'))
        self.assertEqual(hit.candidates[0]['distinct_terms'], 1)
        self.assertEqual(self.trial('speling', 'office').text, 'speling')
        self.assertEqual(self.trial('Speling').text, 'Speling')
        self.assertEqual(self.trial('comittee').text, 'comittee')
        self.assertEqual(self.trial().text, 'Wilowbrook')
        self.o.retract(label)
        self.assertEqual(self.trial('speling').text, 'speling')

    def test_scope_and_undo(self):
        self.o.add_term('Willowbrook', context=['registry'])
        self.assertEqual(self.trial().text, 'Wilowbrook')
        key = self.teach()
        self.assertEqual(self.trial().text,'Willowbrook')
        self.assertEqual(self.trial(cue='registrybook').text, 'Wilowbrook')
        for other in (self.enter('other'), self.enter('catalog', engine='windows'),
                      self.enter('catalog', adaptive=False)):
            self.assertEqual(other.correct('speling', context='registry').text, 'speling')
        self.enter('catalog').retract(key)
        self.assertEqual(self.trial().text, 'Wilowbrook')

    def test_competing_dictionary_entries(self):
        self.teach()
        self.o.add_term('Willowbrook', context=['registry'])
        self.o.add_term('Wilowbrookx', context=['registry'])
        self.assertEqual(self.trial().text,'Wilowbrook')

    def test_default_blocks_unlisted_names(self):
        self.o.add_term('Willowbrook', context=['registry'])
        self.teach()
        opened = self.enter('catalog')
        self.assertEqual(opened.correct('Wilowbrook', context='registry').text, 'Wilowbrook')
        for flag in (1, 'false', None):
            with self.assertRaises(ValueError):
                self.enter('catalog', closed_catalog=flag)

    def test_exclude_and_keep(self):
        self.o.add_term('Willowbrook', context=['registry'], exclude=['draft'])
        self.teach()
        self.assertEqual(self.trial(cue='registry draft').text, 'Wilowbrook')
        self.teach('Wilowbrook','Wilowbrook')
        self.assertEqual(self.trial().text, 'Wilowbrook')

    def test_protected_words_and_confidence(self):
        self.teach()
        self.assertEqual(self.trial('speling', protected=True).status, 'protected')
        self.assertEqual(self.trial('speling12').status, 'protected')
        self.assertEqual(self.trial('speling', ocr_confidence=.999).basis, 'ocr-veto')
        self.assertEqual(self.trial('piling').text, 'piling')
        self.assertEqual(self.trial('bilon').text, 'bilon')

    def test_different_glyph_requires_independent_words(self):
        self.o.add_term('Wildbrook', context=['registry'])
        for _ in range(3):
            self.teach('Quimcrest','Quilcrest')
        self.assertEqual(self.trial('Wifdbrook').text, 'Wifdbrook')
        self.teach('Sunmyford','Sunnyford')
        key = self.teach('Harmondville','Hammondville')
        hit = self.trial('Wifdbrook')
        self.assertEqual(hit.text,'Wildbrook')
        self.assertEqual(hit.candidates[0]['distinct_terms'], 3)
        self.o.retract(key)
        self.assertEqual(self.trial('Wifdbrook').text, 'Wifdbrook')

    def test_conflicting_labels_and_stopword(self):
        self.teach(cue='with')
        self.assertEqual(self.trial('speling','with').text, 'speling')
        self.teach()
        self.teach('Quilbrook','Quilbrooks')
        self.assertEqual(self.trial('speling').text, 'speling')

    def test_passage_protection_and_threshold(self):
        self.teach()
        self.assertEqual(self.o.correct_text('registry speling').text, 'registry spelling')
        for t in ['registry\nspeling','registry   speling','registry /file/speling','speling']:
            self.assertEqual(self.o.correct_text(t).text,t)
        t='registry speling'
        self.assertEqual(self.o.correct_text(t,min_confidence='high').text,t)

    def test_ui_first_label_reopen_and_undo(self):
        def call(action, **args):
            return Session(self.folder).route('learning/'+action, dict(project='catalog',**args))
        key = self.teach()
        hit = call('review', text='speling registry')
        self.assertEqual(hit['preview'],'spelling registry')
        self.assertEqual(hit['words'][0]['source'],'cross-word')
        self.assertEqual(len(call('list')['history']),1)
        call('undo', id=key, revision=hit['revision'])
        self.assertEqual(call('review', text='speling registry')['preview'],'speling registry')
