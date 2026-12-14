"""Check release documentation without network access, OCR models or private data."""
from pathlib import Path
import copy
import json
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT/'benchmarks/render.py'))


class ComparisonTests(unittest.TestCase):
    def test_paired_bars_and_guards(self):
        import xml.etree.ElementTree as ET
        data = json.loads((ROOT/'benchmarks/three-scales.json').read_text('utf8'))
        groups = MODULE["paired_summary"](data)
        for mobile in (True, False):
            svg = ET.fromstring(MODULE["chart_svg"](data, True, mobile))
            bars = {b.get("id"): float(b.get("width")) for b in svg.iter()
                    if b.tag.endswith("}rect") and b.get("id")}
            self.assertEqual(len(bars), 27)
            for size, (count, n, engines) in groups.items():
                self.assertEqual(count,500)
                for engine, row in engines.items():
                    for field in ("raw","solo","hybrid"):
                        width = bars[f"{size}-{engine}-{field}"]
                        self.assertAlmostEqual(width/(86 if mobile else 214),1-row[field]/n,places=6)
        data["scales"]["75"].popitem()
        with self.assertRaises(ValueError):
            MODULE["paired_summary"](data)

    def test_vision_pairing_and_scaling(self):
        import xml.etree.ElementTree as ET
        lib = runpy.run_path(str(ROOT/"benchmarks/vision_chart.py"))
        data = json.loads((ROOT/"benchmarks/vision-500.json").read_text("utf8"))
        old = json.loads((ROOT/"benchmarks/three-scales.json").read_text("utf8"))
        scores = lib["summarize"](data, old)
        self.assertEqual(lib["totals"](scores),
                         {"paddle":881, "glm":116, "qwen":787, "vl":3033})
        self.assertEqual(lib["edit_change"](116,881,False),"−86.83%")
        self.assertEqual(lib["edit_change"](3033,881,True),"+244.27%")
        self.assertEqual(lib["edit_change"](0,0,False),"—")
        self.assertIn("−86.83%",lib["headline"](scores, False))
        self.assertIn("+244.27%",lib["svg"](scores,data["version"],False,True))
        for mobile in (True,False):
            svg = ET.fromstring(lib["svg"](scores,data["version"],True,mobile))
            bars = {b.get("id"):float(b.get("width")) for b in svg.iter()
                    if b.tag.endswith("}rect") and b.get("id")}
            self.assertEqual(len(bars),36)
            for size,group in scores.items():
                for name, row in group.items():
                    for field in ("raw","final"):
                        w = bars[f"s{size}-{name}-{field}"]
                        self.assertAlmostEqual(w/(98 if mobile else 213), row[field], places=6)
        sample = next(iter(data["scales"]["50"].values()))
        sample["sha"]="0"*64
        with self.assertRaises(ValueError):
            lib["summarize"](data,old)

    def test_current_and_bilingual(self):
        MODULE['update'](check=True)

    def test_unpaired_data_rejected(self):
        data = json.loads((ROOT/'benchmarks/english.json').read_text('utf8'))
        for field in ['prose-normal','prose-medium','prose-resized','code-small']:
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
        groups = MODULE["summarize"](data)
        for zh in (False, True):
            for mobile in (False, True):
                svg = ET.fromstring(MODULE['chart_svg'](data, zh, mobile))
                bars = {el.attrib['id']:el for el in svg.iter()
                        if el.tag.endswith('}rect') and 'id' in el.attrib}
                self.assertEqual(len(bars), 27)
                for group, *_ in MODULE["SIZES"]:
                    _,n,runs = groups[group]
                    for key,row in runs.items():
                        for field in MODULE["SERIES"]:
                            mark = bars[f"{group}-{key}-{field}"]
                            self.assertAlmostEqual(float(mark.get("width"))/(86 if mobile else 214),
                                                   max(0,1-row[field]/n),places=6)
                self.assertFalse(any(el.tag.endswith('}script') for el in svg.iter()))

    def test_chart_reacts_to_new_counts_and_regressions(self):
        data = json.loads((ROOT/'benchmarks/english.json').read_text('utf8'))
        for image in data['groups']['prose-small'].values():
            values = image['engines']['paddle']
            values['empty'] = 0
            values['edits'][2:4] = [1,2]
        _, n, runs = MODULE["summarize"](data)["prose-small"]
        self.assertIn(f"{1-runs['paddle']['current_retry']/n:.2%}",MODULE["chart_svg"](data,False))
        self.assertIn("−",MODULE["gain"](1,2,100,True))

    def test_top_picture_points_to_the_generated_files(self):
        for zh, filename in ((False,'README.md'),(True,'README.zh-CN.md')):
            text = (ROOT/filename).read_text('utf8')
            tag = 'zh-CN' if zh else 'en'
            self.assertTrue(text.startswith(MODULE['CHART_START']))
            first = text.split(MODULE['CHART_END'],1)[0]
            self.assertIn('srcset="benchmarks/vision-'+tag+'-mobile.svg"',first)
            self.assertIn('src="benchmarks/vision-'+tag+'.svg"',first)
            self.assertIn('alt="',first)
            self.assertIn('benchmarks/model-study.md', first)
            self.assertIn('benchmarks/vision.md', first)
            self.assertIn('src="benchmarks/models-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('src="benchmarks/ocr-'+tag+'.svg"', text.split(MODULE["START"])[1])

    def test_model_study_scales_and_denominators(self):
        from xml.etree import ElementTree as ET
        study = json.loads((ROOT/'benchmarks/model-study.json').read_text('utf8'))
        MODULE['validate_study'](study)
        for mobile in (False,True):
            svg = ET.fromstring(MODULE["model_svg"](study,True,mobile))
            bars = {e.get("id"):float(e.get("width")) for e in svg.iter()
                    if e.tag.endswith("}rect") and e.get("id")}
            self.assertEqual(len(bars),54)
            for size,block in study['groups']['local50'].items():
                for key,_,last in MODULE["STUDY_ENGINES"]:
                    for stage in ("raw","zoom",last):
                        mode = key+"_"+stage
                        expected = max(0,1-block["runs"][mode]["edits"]/block["letters_digits"])
                        self.assertAlmostEqual(bars[f"s{size}-{mode}"]/(96 if mobile else 222),expected,places=6)
        self.assertIn("4 passages only",MODULE["model_svg"](study,False,True))
        study["groups"]["shared4"]["50"]["images"]=50
        with self.assertRaises(ValueError):
            MODULE['validate_study'](study)

    def test_bounded_accuracy_and_percentage_points(self):
        accuracy = MODULE['accuracy']
        self.assertEqual(accuracy(0, 100), 1)
        self.assertEqual(accuracy(100, 100), 0)
        self.assertEqual(accuracy(125, 100), 0)
        self.assertAlmostEqual(accuracy(36, 6852), 1 - 36/6852)
        gain = MODULE['gain']
        self.assertEqual(gain(132, 36, 6852, False), '+1.40 pp')
        self.assertEqual(gain(132, 36, 6852, True), '+1.40 个百分点')
        self.assertEqual(gain(0, 1, 100, False), '−1.00 pp')
        self.assertEqual(gain(105, 125, 100, False), 'No change')

    def test_full_track_means_perfect(self):
        from xml.etree import ElementTree as ET
        data = json.loads((ROOT/'benchmarks/english.json').read_text('utf8'))
        for image in data['groups']['prose-small'].values():
            values = image['engines']['paddle']
            values['empty'] = 0
            values['edits'][0] = 2 * image['chars']
            values['edits'][2:4] = [image['chars'],0]
        for mobile in (False,True):
            svg = ET.fromstring(MODULE['chart_svg'](data,True,mobile))
            bars = {e.get('id'): float(e.get('width')) for e in svg.iter()
                    if e.tag.endswith('}rect') and e.get('id')}
            self.assertEqual(bars['prose-small-paddle-raw'],0)
            self.assertEqual(bars['prose-small-paddle-old_retry'],0)
            self.assertEqual(bars['prose-small-paddle-current_retry'],86 if mobile else 214)


if __name__ == '__main__':
    unittest.main()
