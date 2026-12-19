"""Folder, review, pairing and export contracts. Never install a reader."""
import csv
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/"skills/ocr-context-corrector/scripts"
sys.path[:0]=[str(SCRIPTS),str(ROOT/"installer")]
from adaptive_ocr import Pipeline, export_batch, plan_batch, run_batch, score_page
from adaptive_ocr.batch import decode_image
from wizard import Session
from batch_server import BatchJob

IMAGES=all(find_spec(mod) for mod in ("cv2","numpy","PIL"))
RAW="The optional arqument is missing."
GOOD=RAW.replace("arqument","argument")
TSV=("level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
     "5\t1\t1\t1\t1\t1\t2\t2\t10\t8\t93\tReading\n")


class BatchTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.src=self.root/"输入"
        self.src.mkdir()

    def put(self,name,value):
        p=self.src/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(value if isinstance(value,bytes) else value.encode())
        return p

    def session(self):
        with patch("wizard.recommend",return_value="light"):
            return Session(self.root,discover=False)

    def test_relative_paths_natural_order_and_ambiguous_stems(self):
        names=["B/p2.png","A/p10.JPG","A/p2.PNG","A/p2.bmp","A/p2.ref.txt",
               "A/p2.PNG.ref.txt","unrelated.pdf"]
        plan=plan_batch(names,references=["B/p2.txt","C/p2.txt"])
        self.assertEqual([p["index"] for p in plan["items"]],[3,2,1,0])
        self.assertTrue(plan["items"][0]["reference_error"])
        self.assertEqual(plan["items"][1]["answer"],("input",5))
        self.assertIsNone(plan["items"][2]["answer"])
        self.assertEqual(plan["items"][3]["answer"],("reference",0))
        self.assertEqual((plan["ignored"],plan["unused"]),(1,2))
        for path in ("../a.png","D:/a.png","sub/../a.png","/abs.png","a\\b.png","a\nb.png"):
            self.assertRaises(ValueError,plan_batch,[path])

    def test_ambiguous_reference_never_falls_back_to_filename(self):
        p=plan_batch(["folder/item.png","folder/item.ref.txt"],references=["folder/item.TXT"])
        self.assertIsNone(p["items"][0]["answer"])
        self.assertTrue(p["items"][0]["reference_error"])
        self.assertIsNone(plan_batch(["folder/item.png"],references=["item.txt"])["items"][0]["answer"])

    def test_text_review_with_nested_references_and_failure_isolation(self):
        self.put("A/p2.txt",RAW)
        self.put("A/p10.json",b"{bad")
        self.put("B/p2.json",json.dumps({"text":"你好","raw":"你号"}))
        self.put("B/p3.tsv",TSV)
        self.put("answers/A/p2.txt",b"\xef\xbb\xbf"+GOOD.encode())
        self.put("answers/B/p2.txt","你好")
        prior={p:p.read_bytes() for p in self.src.rglob("*") if p.is_file()}
        seen=[]
        with Pipeline(lambda _:self.fail("Unexpected OCR"),learning=True) as pipe:
            before=pipe.corrector.inspect()
            result=run_batch(self.src,kind="text",pipeline=pipe,references=self.src/"answers",
                             progress=lambda i,n,r:seen.append((i,n)))
            self.assertEqual(before,pipe.corrector.inspect())
        self.assertEqual([r["status"] for r in result],["ok","error","ok","ok"])
        self.assertEqual(seen,[(1,4),(2,4),(3,4),(4,4)])
        self.assertEqual(result[0]["preview"],GOOD)
        self.assertEqual(result[0]["evaluation"]["stages"][2]["fixed"],1)
        self.assertEqual(result[2]["raw"],"你号")
        self.assertEqual(result[3]["reading"],"Reading")
        self.assertIsNone(result[3]["evaluation"]["stages"][0]["errors"])
        self.assertEqual(prior,{p:p.read_bytes() for p in prior})

    def test_bad_or_empty_reference_keeps_page_without_score(self):
        for i,answer in enumerate([b"\xff",b"  ",b"t"*12001,b"bad\0file"]):
            self.put(f"{i}.txt",GOOD)
            self.put(f"{i}.ref.txt",answer)
        result=run_batch(self.src,kind="text")
        self.assertEqual(len(result),4)
        for row in result:
            self.assertTrue(row["reference_error"])
            self.assertEqual(row["status"],"ok")
            self.assertIsNone(row["evaluation"]["reference_chars"])

    def test_stop_between_files(self):
        for i in range(3):
            self.put(str(i)+".txt","hello")
        calls=[]
        rows=run_batch(self.src,kind="text",cancel=lambda:len(calls)==1,
                       progress=lambda *args:calls.append(args))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["name"],"0.txt")

    def test_manual_review_is_separate_and_archive_has_no_reference(self):
        self.put("A/n.txt",RAW)
        self.put("B/n.txt","line two")
        self.put("C/bad.json","[")
        rows=run_batch(self.src,kind="text")
        row=rows[0]
        row.update(final=RAW,confirmed=True,reference="NEVER_EXPORT",answer="NEVER_EXPORT")
        row["evaluation"]=score_page(row,GOOD)
        self.assertEqual(row["evaluation"]["stages"][-1]["introduced"],1)
        rows.append(dict(name="D/n.txt",status="pending"))
        with ZipFile(BytesIO(export_batch(rows))) as z:
            self.assertEqual(set(z.namelist()),{"text/0001-n.txt","text/0002-n.txt","report.csv","results.json"})
            self.assertEqual(z.read("text/0001-n.txt").decode(),RAW)
            self.assertEqual(z.read("report.csv"),export_batch(rows,"csv"))
            self.assertNotIn(b"NEVER_EXPORT",z.read("results.json"))
            self.assertEqual(json.loads(z.read("results.json"))["items"][0]["preview"],GOOD)
            metric=next(csv.DictReader(StringIO(z.read("report.csv").decode("utf-8-sig"))))
            self.assertEqual(float(metric["change_pp"]),0)
            self.assertEqual(metric["final_introduced"],"1")
        self.assertIn(b"line two",export_batch(rows,"txt"))
        self.assertRaises(ValueError,export_batch,[dict(name="../escape",status="pending")])

    def test_spreadsheet_cells_are_plain_text(self):
        report=export_batch([dict(name="=1+1.txt",status="error",error="  @SUM(A1:A2)")],"csv")
        row=next(csv.DictReader(StringIO(report.decode("utf-8-sig"))))
        self.assertEqual(row["file"],"'=1+1.txt")
        self.assertTrue(row["error"].startswith("'"))

    def test_command_line_without_image_dependencies_and_no_overwrite(self):
        self.put("sample.txt",RAW)
        self.put("sample.ref.txt",GOOD)
        out=self.root/"report.zip"
        cmd=[sys.executable,"-I","-S","-B",str(SCRIPTS/"pipeline.py"),"batch",str(self.src),str(out),"--text-input"]
        run=subprocess.run(cmd,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertEqual(json.loads(run.stdout)["scored"],1)
        original=out.read_bytes()
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        self.assertEqual(out.read_bytes(),original)

    def test_desktop_job_is_read_only_scoped_and_exclusive(self):
        s=self.session()
        options=dict(kind="text",project="食材")
        rev=s.route("learning/list",options)["revision"]
        s.route("learning/confirm",dict(options,revision=rev,raw="MISQ",actual="MISO",cues=["soybean"]))
        db=self.root/"learning.sqlite3"
        original=db.read_bytes()
        with patch.object(BatchJob,"_read",side_effect=AssertionError("unexpected OCR")):
            token=s.route("batch/open",options)["token"]
            self.assertRaises(ValueError,s.route,"batch/open",options)
            self.assertRaises(ValueError,s.route,"batch/end",dict(token="wrong"))
            self.assertRaises(ValueError,s.route,"learning/confirm",options)
            a=s.route("batch/item",dict(token=token,data=b"soybean MISQ",extension=".txt"))
            self.assertEqual(a["preview"],"soybean MISO")
            self.assertEqual(s.route("batch/item",dict(token=token,data=b"[",extension=".json"))["status"],"error")
            self.assertEqual(s.route("batch/item",dict(token=token,data=RAW.encode(),extension=".txt"))["preview"],GOOD)
            s.route("batch/end",dict(token=token))
            self.assertFalse(s.busy)
            self.assertRaises(ValueError,s.route,"batch/item",dict(token=token,data=b"abc"))
            self.assertEqual(original,db.read_bytes())
            self.assertFalse((self.root/"processing.sqlite3").exists())
            self.assertRaises(ValueError,s.route,"batch/open",dict(kind="images",engine="windows"))

    @unittest.skipUnless(IMAGES,"Image extras")
    def test_image_folder_uses_one_borrowed_reader_and_skips_bad_image(self):
        from PIL import Image
        for i,ext in enumerate(("png","jpg","tif","bmp")):
            Image.new("RGB",(150+i,32),"white").save(self.src/f"file{i}.{ext}")
        self.put("file1a.png",b"bad")
        self.put("file2.ref.txt",GOOD)
        received=[]
        def reader(frame):
            received.append(frame.shape)
            return RAW
        with Pipeline(reader,preprocessing=False) as pipe:
            rows=run_batch(self.src,pipeline=pipe)
            self.assertIs(pipe.engine,reader)
        self.assertEqual(received,[(32,150+i,3) for i in range(4)])
        self.assertEqual([r["status"] for r in rows],["ok","ok","error","ok","ok"])
        self.assertEqual(rows[3]["evaluation"]["stages"][-1]["accuracy_pct"],100)

    @unittest.skipUnless(IMAGES,"Image extras")
    def test_multiple_frames_rejected(self):
        from PIL import Image
        frames=[Image.new("RGB",(16,16),c) for c in ("white","black")]
        stream=BytesIO()
        frames[0].save(stream,format="TIFF",save_all=True,append_images=frames[1:])
        self.assertRaises(ValueError,decode_image,stream.getvalue())

    @unittest.skipUnless(IMAGES,"Image extras")
    def test_worker_shares_one_reader_across_valid_and_invalid_images(self):
        from contextlib import contextmanager
        from io import TextIOWrapper
        from adaptive_ocr import OCR, OCRLine
        import worker
        class Reader:
            def read_lines(self,frame):
                return [OCRLine("Reading",(1,1,40,14))]
        events=[]
        @contextmanager
        def borrow(inst,name,cfg=None):
            events.append(("open",name))
            try:
                yield OCR(Reader())
            finally:
                events.append(("closed",name))
        png=(ROOT/"examples/first-page.png").read_bytes()
        payload=b"".join(str(len(d)).encode()+b"\n"+d for d in [png,b"invalid",png])
        out=TextIOWrapper(BytesIO())
        with patch("setup_core.Installation") as install, patch.object(worker,"open_reader",borrow), \
                patch.object(sys,"stdin",TextIOWrapper(BytesIO(payload))),patch.object(sys,"stdout",out), \
                patch.object(sys,"path",list(sys.path)):
            install.return_value.config.return_value={}
            worker.batch_loop(self.root,"windows","default")
            results=[json.loads(line) for line in out.buffer.getvalue().splitlines()]
        self.assertEqual(events,[("open","windows"),("closed","windows")])
        self.assertEqual(len(results),3)
        self.assertEqual(results[0]["used"],["windows"])
        self.assertIn("error",results[1])
        self.assertEqual(results[2]["text"],"Reading")

    def test_failed_page_keeps_cli_report_and_signals_partial_success(self):
        self.put("ok.txt","文档")
        self.put("bad.json","{")
        out=self.root/"results.json"
        cmd=[sys.executable,"-B","-I","-S",str(SCRIPTS/"pipeline.py"),"batch",str(self.src),str(out),"--text-input"]
        run=subprocess.run(cmd,capture_output=True)
        self.assertEqual(run.returncode,1)
        self.assertEqual(json.loads(run.stdout)["failed"],1)
        self.assertEqual(json.loads(out.read_bytes())["items"][1]["final"],"文档")
