"""Cold-start and low-copy batch export regressions. No installed reader needed."""
from io import BytesIO
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"installer"),str(ROOT/"skills/ocr-context-corrector/scripts")]
sys.path.insert(0,str(ROOT/"benchmarks"))
from adaptive_ocr import __version__, export_batch
from adaptive_ocr.engines import _Worker
from wizard import read_export_rows


class ColdStart(unittest.TestCase):
    def test_start_only_on_explicit_request_and_reuse_one_child(self):
        with patch("adaptive_ocr.engines.subprocess.Popen") as start:
            worker=_Worker(["test.exe"],backend="windows")
            start.assert_not_called()
            worker.start_windows()
            worker.start_windows()
            start.return_value.stdout.readline.return_value=b"[]\n"
            self.assertEqual(worker._exchange(b"test"),[])
            start.assert_called_once()
            start.return_value.stdin.write.assert_called_once_with(b"test\n")
            worker.close()
            start.return_value.stdin.close.assert_called_once()
            self.assertIsNone(worker.process)

    def test_cannot_start_other_readers(self):
        with patch("adaptive_ocr.engines.subprocess.Popen") as start:
            for backend in ("tesseract-js","easyocr","rapidocr",None):
                self.assertRaises(ValueError,_Worker(["test.exe"],backend).start_windows)
            start.assert_not_called()


class StreamExport(unittest.TestCase):
    def setUp(self):
        self.rows=[
            dict(name="一/1.png",status="ok",raw="a\nb",reading="a\nb",preview="a\nβ",final="a\nβ"),
            dict(name="二/1.png",status="ok",raw="z",reading="z",preview="z",final="😃\r\n2"),
            dict(name="broken",status="error",error="bad file"),
            dict(name="next",status="pending"),
        ]
        self.body=b"".join((json.dumps(row,ensure_ascii=False)+"\n").encode("utf8") for row in self.rows)

    def decoded(self):
        return read_export_rows(BytesIO(self.body),len(self.body))

    def test_one_pass_all_formats_match_previous_schema(self):
        # The existing public report lists text stages before page metadata.
        fields=("raw","reading","preview","final","name","status","error")
        ordered=[{k:row[k] for k in fields if k in row} for row in self.rows]
        expected=json.dumps(dict(version=__version__,items=ordered),
                            ensure_ascii=False,allow_nan=False,indent=2).encode()
        self.assertEqual(export_batch(self.decoded(),"json"),expected)
        self.assertEqual(export_batch(self.decoded(),"txt"),export_batch(self.rows,"txt"))
        with ZipFile(BytesIO(export_batch(self.decoded()))) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read("results.json"),expected)
            self.assertEqual(z.read("report.csv"),export_batch(self.decoded(),"csv"))
            self.assertEqual(z.read("text/0002-1.txt").decode(),"😃\r\n2")
            self.assertEqual(len(z.namelist()),4)

    def test_does_not_consume_next_request(self):
        stream=BytesIO(self.body+b"next")
        rows=read_export_rows(stream,len(self.body))
        self.assertEqual(next(rows),self.rows[0])
        self.assertLess(stream.tell(),len(self.body))
        self.assertEqual(list(rows),self.rows[1:])
        self.assertEqual(stream.read(),b"next")

    def test_truncated_or_damaged_data_cannot_create_partial_archive(self):
        for size in (0,-1,64*1024**2+1,len(self.body)-1,len(self.body)+2):
            self.assertRaises(ValueError,export_batch,read_export_rows(BytesIO(self.body),size))
        for suffix in (b"null\n",b"{oops}\n",b'{"name":"../escape.txt","status":"pending"}\n'):
            full=self.body+suffix
            self.assertRaises(ValueError,export_batch,read_export_rows(BytesIO(full),len(full)))
        self.assertRaises(ValueError,export_batch,iter(()))

    def test_export_does_not_include_private_members(self):
        def source():
            for row in self.rows:
                yield dict(row,reference="never_include",answer="never_include",draft="never_include")
        self.assertNotIn(b"never_include",export_batch(source(),"json"))
        with ZipFile(BytesIO(export_batch(source()))) as z:
            for name in z.namelist():
                self.assertNotIn(b"never_include",z.read(name))


class MonitorTests(unittest.TestCase):
    def test_peak_is_simultaneous_and_short_final_block_is_kept(self):
        import soak_resources as metrics
        def sample(a,b,c):
            return {name:dict(rss=m*metrics.MIB,private=m*1024,handles=4,threads=5)
                    for name,m in zip(metrics.ROLES,(a,b,c))}
        points=[(5,sample(8,1,1)),(295,sample(1,7,1)),(300,sample(2,2,2))]
        rows=list(metrics.windows(points))
        self.assertEqual(len(rows),8)
        self.assertEqual(rows[3]["rss_MiB_max"],10)
        self.assertEqual(rows[3]["rss_MiB_median"],9.5)
        self.assertEqual(rows[3]["handles_max"],12)
        self.assertEqual(rows[-1]["start_s"],300)
        self.assertEqual(rows[-1]["samples"],1)
        self.assertRaises(ValueError,list,metrics.windows([points[0],points[0]]))
        self.assertRaises(ValueError,list,metrics.windows([(5,{})]))

    def exercise(self,pages,seconds=0,drift=False):
        from types import SimpleNamespace
        from io import StringIO
        import soak
        proc=object()
        calls=[]
        session=SimpleNamespace(batch=SimpleNamespace(proc=proc))
        def route(action, params):
            calls.append(action)
            if action=="batch/open":
                return {"token":"test"}
            self.assertEqual(params["token"],"test")
            if action=="batch/item":
                if params["data"]==b"invalid-image":
                    return {"status":"error"}
                text=str(len(calls)) if drift else "result"
                return dict(status="ok",raw=text,reading=text,preview=text,warnings=[],
                            review_required=False,engines=["windows"])
        session.route=route
        output=StringIO()
        elapsed=iter(range(0,200))
        with patch.object(soak.time,"monotonic",side_effect=elapsed),patch.object(soak.time,"sleep") as sleep:
            try:
                soak.exercise(session,[Path(__file__)]*2,passes=1,seconds=seconds,
                              report=output,pages=pages,idle=30)
            finally:
                self.assertEqual(calls[-1],"batch/end")
            sleep.assert_called_once_with(30)
        rounds=list(map(json.loads,output.getvalue().splitlines()))
        self.assertEqual(calls.count("batch/item"),3*len(rounds)+1)
        self.assertEqual(rounds[-1]["invalid_rejected"],len(rounds))
        return rounds

    def test_requires_both_time_and_page_count_and_checks_after_invalid(self):
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()):
            self.assertEqual(self.exercise(5)[-1]["pages"],6)
            self.assertGreater(self.exercise(1,seconds=14)[-1]["pages"],2)

    def test_drift_aborts_and_closes_job(self):
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()):
            self.assertRaises(RuntimeError,self.exercise,5,drift=True)
