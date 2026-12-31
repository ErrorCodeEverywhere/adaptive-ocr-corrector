"""The external reader boundary accepts data, never embedded commands."""
from pathlib import Path
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import LocalOCRService, Pipeline, parse_ocr_output

RAW = "The optional arqument is missing."
FIXED = "The optional argument is missing."
BOX = [[1,2],[11,2],[11,9],[1,9]]
TSV = ("level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
       "5\t1\t1\t1\t1\t1\t1\t2\t10\t7\t94\tFirst\n"
       "5\t1\t1\t1\t2\t1\t4\t2\t13\t8\t76\tSecond\n")


class ExternalOutputs(unittest.TestCase):
    def test_review_without_engine_or_feedback(self):
        p = Pipeline(lambda _: self.fail("OCR must not run"), learning=True)
        self.addCleanup(p.close)
        response = {"rec_texts":[RAW,"Name"],"rec_boxes":[[1,2,11,9],[2,5,9,12]],
                    "rec_scores":[.97,.88],"warnings":["verify"]}
        before = p.corrector.inspect()
        result = p.correct_result(response)
        self.assertEqual(result.raw, RAW+"\nName")
        self.assertEqual(result.text, FIXED+"\nName")
        self.assertEqual(result.recognition.lines[1].score,.88)
        self.assertEqual(result.recognition.lines[0].box,(1,2,11,9))
        self.assertIn("verify",result.warnings)
        self.assertEqual(result.findings[0].start,13)
        self.assertEqual(before,p.corrector.inspect())
        self.assertNotIn("ocr",result.timings_ms)

    def test_export_shapes_and_reading_order(self):
        cases = [
            [[BOX,RAW,.93],[BOX,"abc",.81]],
            [[BOX,[RAW,.93]],[BOX,["abc",.81]]],
            {"lines":[{"text":RAW,"box":BOX,"score":.93},{"text":"abc","box":BOX,"score":.81}]},
            {"rec_texts":[RAW,"abc"], "rec_polys":[BOX,BOX], "rec_scores":[.93,.81]},
        ]
        for case in cases:
            with self.subTest(case=case):
                doc=parse_ocr_output(json.dumps(case).encode())
                self.assertEqual(doc.text,RAW+"\nabc")
                self.assertEqual(doc.lines[0].box,(1,2,11,9))
                self.assertEqual(doc.lines[0].score,.93)
        self.assertEqual(parse_ocr_output([RAW,"abc"]).lines,())
        doc=parse_ocr_output(TSV,format="tsv")
        self.assertEqual(doc.text,"First\nSecond")
        self.assertEqual(doc.lines[1].score,.76)

    def test_pass_through_and_custom_path(self):
        data={"data":[{"body":RAW}],"review_required":True, "warnings":["weak"]}
        out=Pipeline().correct_result(data,text_path="data.0.body",protected_spans=[(13,21)])
        self.assertEqual(out.text,RAW)
        self.assertTrue(out.review_required)
        self.assertEqual(out.warnings,("weak",))
        self.assertEqual(Pipeline().correct_result(RAW,format="text").text,FIXED)
        self.assertRaises(ValueError,parse_ocr_output,data,text_path="data.2.body")
        doc=parse_ocr_output({"raw":"uncorrected","text":RAW})
        self.assertEqual(doc.raw,"uncorrected")
        self.assertEqual(doc.text,RAW)

    def test_bad_or_partial_data_is_not_silently_dropped(self):
        for obj in (None,{},[RAW,42],{"rec_texts":["a"],"rec_scores":[]},
                    {"rec_texts":["x"],"rec_boxes":[[5,8,0,2]]},
                    {"rec_texts":["x"],"rec_scores":[1.4]},
                    {"text":"ok","warnings":[False]},{"text":7}):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                parse_ocr_output(obj)
        self.assertRaises(ValueError,parse_ocr_output,b"{bad")
        self.assertRaises(ValueError,parse_ocr_output,TSV+"5\t1\t2",format="tsv")

    def test_correct_cli_json_without_site_packages(self):
        cmd=[sys.executable,"-I","-S","-B",str(SCRIPTS/"pipeline.py"),"correct","-","--format","json"]
        output=json.loads(subprocess.check_output(cmd,input=json.dumps({"rec_texts":[RAW]}).encode()))
        self.assertEqual(output["text"],FIXED)
        self.assertNotIn("ocr",output["timings_ms"])
        self.assertEqual(subprocess.check_output(cmd+["--text","--text-path","result.value"],
                         input=json.dumps({"result":{"value":RAW}}).encode()).decode(),FIXED)

    def test_callback_can_return_paddle_mapping(self):
        data={"rec_texts":[RAW]}
        out=Pipeline(lambda _:data,preprocessing=False).run("source")
        self.assertEqual(out.text,FIXED)
        self.assertIs(out.recognition,data)

    def test_desktop_import_is_read_only(self):
        import tempfile
        sys.path.insert(0,str(ROOT/"installer"))
        from wizard import Session
        with tempfile.TemporaryDirectory() as temp, patch("wizard.recommend",return_value="light"):
            session = Session(Path(temp), discover=False)
            with patch.object(session.install,"worker",side_effect=AssertionError), \
                    patch.object(session.install,"install",side_effect=AssertionError):
                data = dict(content=json.dumps({"pages":[{"value":RAW}]}),
                            format="json",textPath="pages.0.value")
                r = session.route("import-ocr",data)
                self.assertEqual(r["text"],RAW)
                self.assertEqual(session.route("import-ocr",dict(content=TSV,format="tsv"))["lines"],2)
                for bad in ["", "  ", "X"*12001, "a\0b"]:
                    self.assertRaises(ValueError,session.route,"import-ocr",dict(content=bad,format="text"))
                self.assertFalse(list(Path(temp).iterdir()))


class LocalServiceTests(unittest.TestCase):
    def test_invalid_configuration_never_connects(self):
        for port in [0,65536,"1234",True]:
            self.assertRaises(ValueError,LocalOCRService,port)
        for url in ("https://remote.example/ocr","//server/share","/a\r\nb","/../secret","/api?token=key"):
            self.assertRaises(ValueError,LocalOCRService,8123,path=url)

    @patch("adaptive_ocr.local_service.HTTPConnection")
    def test_one_local_request_only(self, connection):
        reply=connection.return_value.getresponse.return_value
        reply.status=200
        reply.read.return_value=json.dumps({"text":RAW}).encode()
        reader=LocalOCRService(8123,path="/v1/read")
        png=b"\x89PNG\r\n\x1a\nsample"
        out=Pipeline(reader,preprocessing=False).run(png)
        self.assertEqual(out.text,FIXED)
        self.assertEqual(connection.call_args.args,("127.0.0.1",8123))
        self.assertEqual(connection.return_value.request.call_count,1)
        self.assertEqual(connection.return_value.request.call_args.kwargs["body"],png)
        connection.return_value.close.assert_called_once()

    @patch("adaptive_ocr.local_service.HTTPConnection")
    def test_reject_redirect_and_oversized_response(self, connection):
        reader=LocalOCRService(8123)
        reply=connection.return_value.getresponse.return_value
        reply.status=302
        png=b"\x89PNG\r\n\x1a\nsample"
        self.assertRaises(RuntimeError,reader,png)
        self.assertEqual(connection.return_value.request.call_count,1)
        reply.status=200
        reply.read.return_value=b"x"*(2*1024*1024+1)
        self.assertRaises(ValueError,reader,png)
        self.assertEqual(connection.return_value.close.call_count,2)

    @patch("adaptive_ocr.local_service.HTTPConnection")
    def test_base64_and_custom_json_paths(self, connection):
        import base64
        reply = connection.return_value.getresponse.return_value
        reply.status=200
        reply.read.return_value=json.dumps({"result":{"lines":[RAW]}}).encode()
        png=b"\x89PNG\r\n\x1a\nexample"
        result=LocalOCRService(8111,request_format="base64",text_path="result.lines")(png)
        self.assertEqual(result.text,RAW)
        req=connection.return_value.request.call_args.kwargs
        self.assertEqual(base64.b64decode(json.loads(req["body"])["image"]),png)
        self.assertEqual(req["headers"]["Content-Type"],"application/json")
