"""Exercise integrated scoring, low resource limits and reading order offline."""
from contextlib import closing
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import hashlib
import json
import os
import sqlite3
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"installer"), str(ROOT/"skills/ocr-context-corrector/scripts")]
from adaptive_ocr.batch import decode_image
from adaptive_ocr.layout import OCRLine
from adaptive_ocr.table_preview import aligned_table_preview
from setup_core import child_env
from wizard import Session, low_capacity, read_batch_request
from worker import limit_image_threads


class CapacityTests(unittest.TestCase):
    def test_auto_mode_uses_hardware_and_current_pressure(self):
        gb=1024**3
        self.assertFalse(low_capacity(12,16*gb,4*gb))
        self.assertTrue(low_capacity(4,16*gb,4*gb))
        self.assertTrue(low_capacity(12,8*gb,4*gb))
        self.assertTrue(low_capacity(12,16*gb,gb))

    def test_low_mode_scoped_to_the_worker(self):
        with TemporaryDirectory() as tmp, patch("wizard.modest_hardware", return_value=False), \
                patch("wizard.recommend",return_value="balanced"):
            normal=Session(Path(tmp),discover=False)
            limited=Session(Path(tmp),discover=False,low_resource=True)
            self.assertEqual((normal.single_idle_seconds,limited.single_idle_seconds),(90,15))
            self.assertTrue(limited.status()["lowResource"])
            self.assertEqual(limited.recommended,"light")
            self.assertEqual(normal.recommended,"balanced")
            self.assertIsNone(limited.install.settings())
            env=child_env(Path(tmp),low_resource=True)
            self.assertEqual(env["MKL_NUM_THREADS"],"1")
            calls=[]
            with patch.dict(sys.modules,cv2=SimpleNamespace(setNumThreads=calls.append)),patch.dict(os.environ,env):
                limit_image_threads()
                self.assertNotIn("AOC_LOW_RESOURCE",child_env(Path(tmp)))
            self.assertEqual(calls,[1])

    @unittest.skipUnless(find_spec("PIL") and find_spec("numpy"),"image extras")
    def test_fast_decode_is_pixel_identical_and_writable(self):
        import numpy as np
        from PIL import Image, ImageOps
        for mode in ("RGB","L","RGBA","P","LA"):
            for fmt in ("TIFF","PNG"):
                with self.subTest(mode=mode,fmt=fmt):
                    img=Image.new(mode,(19,17))
                    if mode=="RGBA":
                        img.putpixel((3,4),(140,80,90,45))
                    elif mode=="RGB":
                        img.putpixel((3,4),(140,80,90))
                    elif mode=="L":
                        img.putpixel((3,4),117)
                    data=BytesIO()
                    img.save(data,format=fmt)
                    with Image.open(BytesIO(data.getvalue())) as source:
                        rgba=ImageOps.exif_transpose(source).convert("RGBA")
                        white=Image.new("RGB",rgba.size,"white")
                        white.paste(rgba,mask=rgba.getchannel("A"))
                        expected=np.array(white)[:,:,::-1]
                    got=decode_image(data.getvalue())
                    self.assertTrue(got.flags.writeable and got.flags.c_contiguous)
                    np.testing.assert_array_equal(got,expected)

    @unittest.skipUnless(find_spec("PIL") and find_spec("numpy"),"image extras")
    def test_transparent_key_and_exif_are_respected(self):
        from PIL import Image
        img=Image.new("RGB",(19,17),(10,20,30))
        data=BytesIO()
        img.save(data,format="PNG",transparency=(10,20,30))
        self.assertTrue((decode_image(data.getvalue())==255).all())
        exif=img.getexif()
        exif[274]=6
        data=BytesIO()
        img.save(data,format="JPEG",exif=exif.tobytes())
        self.assertEqual(decode_image(data.getvalue()).shape,(19,17,3))


class PageTransaction(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with patch("wizard.modest_hardware",return_value=True):
            self.session=Session(Path(folder.name),discover=False)
        self.addCleanup(self.session.end_batch)
        self.settings=dict(kind="text",engine=None,allowed="",closed_catalog=False,project="default")
        self.token=self.session.route("batch/open",self.settings)["token"]

    def begin(self):
        content=b"original"
        manifest=json.dumps(dict(index=0,settings=None,kind="text",items=[
            dict(saved=dict(name="input.txt",status="pending"),bytes=len(content),
                 hash=hashlib.sha256(content).hexdigest())])).encode()
        blob=b"OCRJOB1\n"+f"{len(manifest):08d}".encode()+hashlib.sha256(manifest).hexdigest().encode()+manifest+content
        return self.session.recovery.save(BytesIO(blob),len(blob),"")["revision"]

    def process(self, raw, revision=None):
        info=dict(name="input.txt",answer="private reference",refError="")
        if revision:
            info["checkpoint"]=dict(position=0,done=1,index=0,settings=self.settings,revision=revision)
        header=json.dumps(info,ensure_ascii=False).encode()
        data=header+raw
        stream=BytesIO(data+b"NEXT")
        obj=read_batch_request(stream,len(data),len(header))
        self.assertEqual(stream.read(),b"NEXT")
        return self.session.route("batch/item",dict(token=self.token,extension=".txt",**obj))

    def test_reference_not_sent_to_ocr_or_echoed_when_saving_off(self):
        original=self.session.batch.process
        with patch.object(self.session.batch,"process",wraps=original) as read:
            response=self.process(b"original")
        read.assert_called_once_with(b"original",".txt")
        self.assertNotIn("private reference",json.dumps(response))
        self.assertNotIn("checkpoint",response)
        self.assertFalse(self.session.recovery.path.exists())
        self.assertTrue(response["page"]["evaluation"]["reference_chars"])

    def test_commit_visible_before_reply_and_stale_revision_cannot_overwrite(self):
        rev=self.begin()
        saved=self.process(b"original",rev)
        self.assertEqual(saved["page"]["status"],"ok")
        store=self.session.recovery
        self.assertEqual(store.status(),saved["checkpoint"])
        with closing(sqlite3.connect(store.path)) as db:
            change=json.loads(db.execute("SELECT payload FROM changes").fetchone()[0])
            self.assertNotIn("evaluation",change["saved"])
            self.assertEqual(change["answer"],"private reference")
            self.assertEqual(change["saved"]["raw"],"original")
        self.assertRaises(ValueError,self.process,b"stale",rev)
        self.assertEqual(store.status(),saved["checkpoint"])
        self.assertFalse(self.session.batch.running)
        self.session.end_batch()
        self.assertEqual(store.status(),saved["checkpoint"])

    def test_per_page_error_is_saved_and_retry_does_not_advance_count(self):
        failed=self.process(b"\x00",self.begin())
        self.assertEqual(failed["page"]["status"],"error")
        result=self.process(b"fixed",failed["checkpoint"]["revision"])
        self.assertEqual(result["page"]["status"],"ok")
        self.assertEqual(result["checkpoint"]["done"],1)

    def test_malformed_requests_fail_without_opening_a_checkpoint(self):
        for data,n,h in [(b"[]x",3,2),(b"{}x",4,2),(b"x",1,-1),(b"",0,0),
                         (b"",140001,140000),(b"",21*1024**2,0),(b"{}",2,2)]:
            self.assertRaises(ValueError,read_batch_request,BytesIO(data),n,h)
        self.assertEqual(read_batch_request(BytesIO(b"file"),4,0),dict(data=b"file"))


class GridOrder(unittest.TestCase):
    def test_right_aligned_columns_with_fragmented_caption_and_wrap(self):
        cells=[OCRLine("Annual",(0,0,30,10)),OCRLine("report",(35,0,68,10)),
               OCRLine("16",(72,0,86,10)),OCRLine("Team",(0,30,24,40)),
               OCRLine("North",(0,52,32,62)),OCRLine("Park",(0,68,22,78)),
               OCRLine("Valley",(0,90,30,100)),OCRLine("Work",(90,30,130,40)),
               OCRLine("6",(124,60,130,70)),OCRLine("25",(117,90,130,100)),
               OCRLine("Area",(195,30,220,40)),OCRLine("45",(207,60,220,70)),
               OCRLine("3",(214,90,220,100))]
        raw="\n".join(line.text for line in cells)
        self.assertEqual(aligned_table_preview(cells,raw),
                         "Annual report 16\nTeam\tWork\tArea\nNorth Park\t6\t45\nValley\t25\t3")

    def test_two_numbers_in_one_position_are_not_combined(self):
        cells=self.grid()+[OCRLine("9",(100,42,120,52))]
        raw="\n".join(line.text for line in cells)
        self.assertIsNone(aligned_table_preview(cells,raw))

    def grid(self):
        return [OCRLine(text,(col*100,y,col*100+60,y+10))
                for col,values in enumerate([("Label","A","B"),("Count","13","27"),("Unit","kg","g")])
                for y,text in zip((10,40,70),values)]

    def test_plain_preview_preserves_ocr_cells(self):
        cells=self.grid()
        raw="\n".join(x.text for x in cells)
        self.assertEqual(aligned_table_preview(cells,raw),"Label\tCount\tUnit\nA\t13\tkg\nB\t27\tg")
        self.assertIsNone(aligned_table_preview(cells,raw+" edited"))

    def test_two_columns_prose_and_ambiguous_layouts_are_not_reordered(self):
        cells=self.grid()
        prose=[OCRLine("Prose",line.box) for line in cells]
        for lines in [cells[:6],prose,sorted(cells,key=lambda l:l.box[1]),cells[:-1]]:
            self.assertIsNone(aligned_table_preview(lines,"\n".join(line.text for line in lines)))

    def test_right_aligned_values_keep_their_sign_and_decimal(self):
        cells=self.grid()
        cells[4]=OCRLine("-1.30",(118,40,160,50))
        cells[5]=OCRLine("0.8",(135,70,160,80))
        raw="\n".join(line.text for line in cells)
        self.assertEqual(aligned_table_preview(cells,raw),"Label\tCount\tUnit\nA\t-1.30\tkg\nB\t0.8\tg")

    def test_overlapping_cell_boxes_are_ambiguous(self):
        cells=self.grid()
        cells[1]=OCRLine("Wide text",(0,40,122,50))
        self.assertIsNone(aligned_table_preview(cells,"\n".join(cell.text for cell in cells)))

    def test_missing_right_aligned_value_preserves_empty_cell(self):
        rows=[("Place","Depth","Count","Code"),("Bay","24","15","X"),
              ("Ridge","125",None,"Y"),("Park","3","76","Z")]
        lines=[]
        for c in range(4):
            for r,row in enumerate(rows):
                word=row[c]
                if not word:
                    continue
                w=len(word)*7
                x=100*c + (60-w if c else 0)
                lines.append(OCRLine(word,(x,30*r,x+w,30*r+10)))
        original="\n".join(l.text for l in lines)
        self.assertEqual(aligned_table_preview(lines,original),
                         "Place\tDepth\tCount\tCode\nBay\t24\t15\tX\nRidge\t125\t\tY\nPark\t3\t76\tZ")
        # An orphaned fragment in the gutter cannot safely be assigned.
        lines.append(OCRLine("9",(190,60,197,70)))
        self.assertIsNone(aligned_table_preview(lines,"\n".join(l.text for l in lines)))
