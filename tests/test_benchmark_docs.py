"""Check release documentation without network access, OCR models or private data."""
from pathlib import Path
import copy
import json
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT/'benchmarks/render.py'))


class ComparisonTests(unittest.TestCase):
    def test_current_and_bilingual(self):
        MODULE['update'](check=True)

    def test_unpaired_data_rejected(self):
        data = json.loads((ROOT/'benchmarks/english.json').read_text('utf8'))
        for field in ['prose-normal','prose-resized','code-small']:
            sample = copy.deepcopy(data)
            sample['groups'][field].popitem()
            with self.assertRaises(ValueError):
                MODULE['summarize'](sample)

    def test_missing_engine_rejected(self):
        data = json.loads((ROOT/'benchmarks/english.json').read_text('utf8'))
        image = next(iter(data['groups']['prose-small'].values()))
        del image['engines']['windows']
        with self.assertRaises(ValueError):
            MODULE['summarize'](data)

    def test_bars_have_one_linear_scale(self):
        from xml.etree import ElementTree as ET
        data = json.loads((ROOT/'benchmarks/english.json').read_text('utf8'))
        size, n, runs = MODULE['summarize'](data)['prose-small']
        for zh in (False, True):
            for mobile in (False, True):
                svg = ET.fromstring(MODULE['chart_svg'](data, zh, mobile))
                bars = {el.attrib['id']:el for el in svg.iter()
                        if el.tag.endswith('}rect') and 'id' in el.attrib}
                self.assertEqual(len(bars), 9)
                self.assertEqual(len({b.get('x') for b in bars.values()}), 1)
                for key, row in runs.items():
                    for field in MODULE['SERIES']:
                        mark = bars[key+'-'+field]
                        self.assertAlmostEqual(float(mark.get('width'))/(304 if mobile else 335),
                                               row[field]/max(n,max(r[k] for r in runs.values()
                                                                    for k in MODULE['SERIES'])), places=6)
                self.assertFalse(any(el.tag.endswith('}script') for el in svg.iter()))

    def test_chart_reacts_to_new_counts_and_regressions(self):
        data = json.loads((ROOT/'benchmarks/english.json').read_text('utf8'))
        for image in data['groups']['prose-small'].values():
            values = image['engines']['paddle']
            values['empty'] = 0
            values['edits'][2:4] = [1,2]
        self.assertIn('+100.0%', MODULE['chart_svg'](data,False))
        for image in data['groups']['prose-small'].values():
            image['engines']['paddle']['edits'][2:4] = [0,0]
        self.assertIn('No change', MODULE['chart_svg'](data,False))
        self.assertIn('持平', MODULE['chart_svg'](data,True,True))

    def test_top_picture_points_to_the_generated_files(self):
        for zh, filename in ((False,'README.md'),(True,'README.zh-CN.md')):
            text = (ROOT/filename).read_text('utf8')
            tag = 'zh-CN' if zh else 'en'
            self.assertTrue(text.startswith(MODULE['CHART_START']))
            first = text.split(MODULE['CHART_END'],1)[0]
            self.assertIn('srcset="benchmarks/ocr-'+tag+'-mobile.svg"',first)
            self.assertIn('src="benchmarks/ocr-'+tag+'.svg"',first)
            self.assertIn('alt="',first)

    def test_zero_and_regression(self):
        rate = MODULE['reduction']
        self.assertEqual(rate(0,0),'0.00%')
        self.assertEqual(rate(0,1),'N/A')
        self.assertEqual(rate(4,5),'-25.00%')


if __name__ == '__main__':
    unittest.main()
