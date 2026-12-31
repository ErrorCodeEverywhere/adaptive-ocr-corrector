from pathlib import Path
from importlib.util import find_spec
import sys,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/ocr-context-corrector/scripts'))
from adaptive_ocr.technical import audit_observations

class Evidence(unittest.TestCase):
    def test_measurements_remain_unconfirmed_and_retain_all_observations(self):
        for first,other,risk in [('-3.14','3.14','sign'),('+2','2','sign'),('175','17.5','decimal'),
                                 ('1.25E-03','1.25E+03','exponent'),('mW','MW','unit'),('mm','mm²','unit')]:
            with self.subTest(first=first):
                a=audit_observations('unit' if risk=='unit' else 'number',first,[other,other])
                self.assertTrue(a['review_required'])
                self.assertIn(risk,a['reasons'])
                self.assertEqual(a['text'],first)
                self.assertIn(other,a['alternatives'])
                self.assertFalse(a['confirmed'])
        self.assertTrue(audit_observations('number','-2.5',[])['review_required'])
        self.assertFalse(audit_observations('number','-2.5',['-2.5'])['review_required'])

    def test_rows_come_from_vertical_alignment_never_input_order(self):
        from adaptive_ocr.technical import align_rows
        from adaptive_ocr import OCRLine
        a=[OCRLine(s,box) for s,box in [('6.1',(115,15,148,28)),('6.2',(115,48,148,61)),
             ('-3.1',(40,15,75,28)),('K',(3,15,12,28)),('4.2',(40,48,75,61))]]
        self.assertEqual(align_rows(a,[(10,35),(45,72)]),['K -3.1 6.1','4.2 6.2'])
        self.assertEqual(align_rows(a,[(10,35),(35,42),(45,72)]),['K -3.1 6.1','','4.2 6.2'])

    def test_scientific_data_stays_in_its_row_and_column(self):
        from adaptive_ocr.technical import table_line
        text, cells=table_line(["R 2.1E-03 4.2E+01 8.4E+00","R 2.1E-03 4.2E+01 8.4E+00","R 21E-03 8.4E+00"],3)
        self.assertEqual(text,"R\t2.1E-03\t4.2E+01\t8.4E+00")
        self.assertEqual([x['text'] for x in cells if x['kind']=='number'],['2.1E-03','4.2E+01','8.4E+00'])
        self.assertTrue(all(x['review_required'] for x in cells if x['kind']=='number'))
        self.assertEqual(table_line(['R 2.1E-03 8.4E+00'],3)[0],None)

    def test_disagreement_never_erases_the_sign_and_decimal(self):
        from adaptive_ocr.technical import quantity_line
        t,fields=quantity_line(['Output: -4.5 mV','Output: 45 mV','Output: 45 mV'])
        self.assertEqual(t,'Output: -4.5 mV')
        self.assertTrue(fields[0]['review_required'])
        self.assertIn('sign',fields[0]['reasons'])
        self.assertFalse(fields[1]['review_required'])

    def test_repeated_header_does_not_steal_the_other_reading(self):
        from adaptive_ocr.technical import review_rows
        rows=[['Sensor: 8.4 V','Sensor: 8.4 V','Sensor: 8.4 V'],
              ['Sensor: 8.4 mV','Sensor: 8.4 mV','Sensor: 8.4 mV']]
        text,items=review_rows('Sensor: 84 V\nSensor: 8.4 mV',rows,[[0,0,74,20],[0,25,83,44]],False)
        self.assertEqual(text,'Sensor: 8.4 V\nSensor: 8.4 mV')
        self.assertEqual([f['text'] for f in items],['8.4','V','8.4','mV'])
        self.assertIn('decimal',items[0]['reasons'])
        self.assertEqual(items[2]['row'],2)
        self.assertEqual(items[0]['box'],[0,0,74,20])

    def test_signs_and_powers_are_not_assumed_from_the_site_or_units(self):
        from adaptive_ocr.technical import _superscript,quantity_line
        self.assertEqual(_superscript("Area: 4 mm 3",False),"Area: 4 mm³")
        self.assertEqual(_superscript("Length: 4 mm",True),"Length: 4 mm")
        text,items=quantity_line(['Delta: -8.0 F (-22.2 C)','Delta: 8.0 F (22.2 C)'])
        self.assertEqual(items[2]['text'],'-22.2')
        self.assertIn('sign',items[2]['reasons'])

    @unittest.skipUnless(find_spec("numpy"), "Numeric grid test needs the optional image dependencies")
    def test_physical_grid_keeps_empty_middle_cell_and_label_separate(self):
        from adaptive_ocr.technical import grid_evidence
        from adaptive_ocr import OCRLine
        import numpy as np
        frame=np.full((120,260),255,np.uint8)
        boxes=[];words=[]
        for i,y in enumerate([12,39,66,93]):
            xs=[24,105,185] if i<3 else [24,185]
            for j,x in enumerate(xs):
                frame[y:y+11,x:x+50]=0
                words.append(OCRLine(str(100+i*3+j),(x*3,y*3,(x+50)*3,(y+11)*3)))
            boxes.append([24,y,235,y+11])
        rows=grid_evidence(frame,boxes,words)
        self.assertEqual(rows[3][0],['109','','110'])
        self.assertEqual(rows[0][0],['100','101','102'])

    def test_export_preserves_field_data_but_not_arbitrary_user_metadata(self):
        from adaptive_ocr import export_batch
        import json
        item=audit_observations('number','1.2',['12'])
        item.update(row=1,column=1,label='Output',box=[10,5,25,20],reference='DO NOT INCLUDE')
        row=dict(name='one.png',status='ok',raw='12',reading='1.2',preview='1.2',final='1.2',
                 review_evidence=dict(policy='shared',regions=[],views=[dict(source='page',text='12')],fields=[item]))
        result=json.loads(export_batch([row],'json'))['items'][0]['review_evidence']['fields'][0]
        self.assertEqual(result['alternatives'],['12'])
        self.assertNotIn('reference',result)
        item['box']=[13,0,11,3]
        with self.assertRaises(ValueError):export_batch([row],'json')

    def test_field_confirmation_must_preserve_observed_text(self):
        from adaptive_ocr.technical import export_fields
        item=audit_observations('number','-2',['2'])
        item.update(row=1,column=1,label='Output',box=[1,3,7,15],confirmed=True,reviewed_value='2')
        out=export_fields([item])[0]
        self.assertEqual(out['text'],'-2')
        self.assertEqual(out['reviewed_value'],'2')
        self.assertTrue(out['confirmed'])
        item.pop('reviewed_value')
        with self.assertRaises(ValueError):export_fields([item])

    def test_scientific_exponent_orphan_and_mixed_sign_must_remain_for_review(self):
        from adaptive_ocr.technical import review_rows
        rows=[['18','18','18'],['A 1.3E-03 5.2E+03']*3,['B 2.2E-03 2.3E+03']*3]
        boxes=[[0,i*20,200,15+i*20] for i in range(3)]
        grid={i:([a,b],[[20,i*20,88,i*20+15],[102,i*20,188,i*20+15]],True)
              for i,a,b in [(1,'1.3E-03','5.2E+03'),(2,'2.2E-03','2.3E+03')]}
        text,items=review_rows('18\nA 1.3E-03 5.2E+03\nB 2.2E-03 2.3E+03',rows,boxes,True,grid)
        self.assertEqual(items[0]['kind'],'identifier')
        self.assertTrue(items[0]['review_required'])
        self.assertEqual(items[0]['text'],'18')
        self.assertFalse(text.startswith('Z'))
