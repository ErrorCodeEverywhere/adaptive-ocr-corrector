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
        rates = lib["overall"](scores)
        for key,edits in {"paddle":881, "glm":116, "qwen":787, "vl":3033}.items():
            self.assertAlmostEqual(rates[key], 1-edits/419574)
        self.assertEqual(lib["point_change"](rates["glm"], rates["paddle"]),"+0.182")
        self.assertEqual(lib["point_change"](rates["vl"], rates["paddle"]),"−0.513")
        self.assertEqual(lib["point_change"](1,1),"0.000")
        self.assertIn("99.972%",lib["headline"](scores, False))
        self.assertIn("−0.513",lib["svg"](scores,data["version"],False,True))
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

    def test_router_scores_and_pairing(self):
        import xml.etree.ElementTree as ET
        m = runpy.run_path(str(ROOT/"benchmarks/router_chart.py"))
        old = json.loads((ROOT/"benchmarks/vision-500.json").read_text("utf8"))
        new = json.loads((ROOT/"benchmarks/routing-500.json").read_text("utf8"))
        scores = m["summarize"](new,old)
        for mobile in (False,True):
            chart=ET.fromstring(m["graphic"](scores,new["version"],True,mobile))
            bars={el.get("id"):float(el.get("width")) for el in chart.iter()
                  if el.tag.endswith("}rect") and el.get("id")}
            self.assertEqual(len(bars),24)
            for size,items in scores.items():
                for key,row in items.items():
                    for field in ("old","new"):
                        width=bars[f"r{size}-{key}-{field}"]
                        self.assertAlmostEqual(width/(100 if mobile else 190),row[field],places=6)
        new["scales"]["100"].popitem()
        with self.assertRaises(ValueError):
            m["summarize"](new,old)

    def test_review_counts(self):
        lib = runpy.run_path(str(ROOT/"benchmarks/router_chart.py"))
        data = json.loads((ROOT/"benchmarks/review-500.json").read_text("utf8"))
        base = json.loads((ROOT/"benchmarks/routing-500.json").read_text("utf8"))
        results = lib["review_counts"](data,base)
        self.assertEqual(results["accurate"],[578,538,40])
        self.assertEqual(results["balanced"],[182,180,2])
        item = next(iter(data["scales"]["50"].values()))
        item["accurate"] = [1,1]
        with self.assertRaises(ValueError):
            lib["review_counts"](data,base)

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

    def test_model_colors_and_current_scores(self):
        import xml.etree.ElementTree as ET
        palette = MODULE["COLORS"]
        mapping = {"PP-OCRv5":"paddle","Windows OCR":"windows","Tesseract.js":"tess",
                   "GLM-OCR":"glm","Qwen3-VL-2B":"qwen","PaddleOCR-VL":"vl"}
        self.assertEqual(len({palette[k] for k in mapping.values()}),6)
        for path in (ROOT/"benchmarks").glob("*.svg"):
            texts = [el for el in ET.parse(path).iter() if el.tag.endswith("}text")]
            for name,key in mapping.items():
                matches = [t for t in texts if name in t.text and t.get("font-weight") in ("600","700")]
                if path.name.startswith("engines-"):
                    self.assertGreaterEqual(len(matches),3)
                for t in matches:
                    self.assertEqual(t.get("fill"),palette[key], (path.name,t.text))
            if path.name.startswith("engines-"):
                labels = {t.text for t in texts}
                self.assertTrue({"99.973%", "99.853%", "99.812%", "99.790%",
                                 "+0.183", "+0.063", "+0.022"} <= labels)
                self.assertTrue(any("越高越好" in v or "higher is better" in v for v in labels))
            if path.name.startswith(("engines-", "vision-", "routing-")):
                self.assertNotRegex(path.read_text("utf8"), r"越少越好|lower is better|总错误数|total edits")
            if path.name.startswith("routing-"):
                self.assertIn("99.972% → 99.973%", {t.text for t in texts})

    def test_handoff_chart_uses_measured_workflow_counts(self):
        import xml.etree.ElementTree as ET
        folder = ROOT / "benchmarks"
        for lang in ("en", "zh-CN"):
            for suffix in ("", "-mobile"):
                root = ET.parse(folder / f"six100-{lang}{suffix}.svg")
                labels = [el.text for el in root.iter() if el.tag.endswith("}text")]
                self.assertIn("1.0.0", labels[0])
                self.assertFalse({"All", "合计", "综合"}.intersection(labels))
                self.assertNotIn(" pp", " ".join(labels))
                for scale in ("100%", "75%", "50%"):
                    self.assertEqual(labels.count(scale), 6)
                self.assertNotIn("0.41", " ".join(labels))
                self.assertNotIn("66.07%", labels)  # Separate development build.
                self.assertNotIn("87.98%", labels)
                self.assertNotIn("97.52%", labels)
                for name, expected in (("Windows OCR", ["4.05%", "41.79%", "39.94%", "39.94%"]),
                                       ("PP-OCRv5", ["80.18%", "81.46%", "97.38%", "97.40%"])):
                    start = labels.index("50%", labels.index(name))
                    self.assertEqual(labels[start+1:start+5], expected)

    def test_top_picture_points_to_the_generated_files(self):
        for zh, filename in ((False,'HISTORY.md'),(True,'HISTORY.zh-CN.md')):
            text = (ROOT/filename).read_text('utf8')
            tag = 'zh-CN' if zh else 'en'
            self.assertTrue(text.startswith(MODULE['CHART_START']))
            first = text.split(MODULE['CHART_END'],1)[0]
            self.assertIn('srcset="benchmarks/six100-'+tag+'-mobile.svg"',first)
            self.assertIn('src="benchmarks/six100-'+tag+'.svg"',first)
            self.assertIn('alt="',first)
            self.assertIn('benchmarks/six100.md', first)
            self.assertIn('benchmarks/prose41.md', text)
            self.assertIn('src="benchmarks/prose41-'+tag+'.svg"',text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/clean40.md', text)
            self.assertIn('src="benchmarks/clean40-'+tag+'.svg"',text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/validation39.md', text)
            self.assertIn('src="benchmarks/validation39-'+tag+'.svg"',text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/order38.md', text)
            self.assertIn('src="benchmarks/order38-'+tag+'.svg"',text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/select37.md', text)
            self.assertIn('src="benchmarks/select37-'+tag+'.svg"',text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/mixed36.md', text)
            self.assertIn('src="benchmarks/mixed36-'+tag+'.svg"',text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/auto35.md', text)
            self.assertIn('src="benchmarks/auto35-'+tag+'.svg"',text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/six34.md', text)
            self.assertIn('src="benchmarks/six34-'+tag+'.svg"',text.split(MODULE['START'])[1])
            self.assertIn('benchmarks/cross33.md', text)
            self.assertIn('benchmarks/values32.md', text)
            self.assertIn('src="benchmarks/values32-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/schedule31.md', text)
            self.assertIn('src="benchmarks/schedule31-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/cells30.md', text)
            self.assertIn('src="benchmarks/cells30-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/field29.md', text)
            self.assertIn('src="benchmarks/field29-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/queue28.md', text)
            self.assertIn('src="benchmarks/queue28-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/precision27.md', text)
            self.assertIn('src="benchmarks/precision27-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/transfer26.md', text)
            self.assertIn('src="benchmarks/transfer26-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/learning.md', text)
            self.assertIn('src="benchmarks/learning-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/independent.md', text)
            self.assertIn('src="benchmarks/independent-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('src="benchmarks/engines-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('benchmarks/model-study.md', text)
            self.assertIn('benchmarks/vision.md', text)
            self.assertIn('benchmarks/routing.md', text)
            self.assertIn('src="benchmarks/routing-'+tag+'.svg"', text.split(MODULE["START"])[1])
            self.assertIn('src="benchmarks/vision-'+tag+'.svg"', text.split(MODULE["START"])[1])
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
