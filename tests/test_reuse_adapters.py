"""Reusing a verified source is distinct from merely finding files."""
import base64
from importlib.util import find_spec
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"installer"),str(ROOT/"skills/ocr-context-corrector/scripts")]
from adaptive_ocr import OCR, OCRRouter, Pipeline, parse_ocr_output
from adaptive_ocr.external import UmiReader, ExistingReader, rapid_rows
from discovery import valid_reference
from existing import (python_options, python_roots, find_umi, umi_source, hashes,
                      CLASSIFIERS, RAPID_MODELS)
from setup_core import Installation, VERSION
from wizard import Session
from python_reader import create, offline
import worker

IMAGE=all(find_spec(k) for k in ("PIL","numpy","cv2"))
BOX=[[1,2],[50,2],[50,12],[1,12]]
ROW={"text":"Example","box":BOX,"score":.9}


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.env={"USERPROFILE":str(self.root),"VIRTUAL_ENV":str(self.root/"venv")}
        self.prefix=self.root/"venv"
        self.lib=self.prefix/"Lib/site-packages"
        self.exe=self.file(self.prefix/"Scripts/python.exe")
        self.file(self.prefix/"pyvenv.cfg","version = 3.12.1")
        self.models=self.root/".EasyOCR/model"

    def file(self,path,data="test"):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(data,encoding="utf8")
        return path

    def dependencies(self,modules,lib=None):
        for name in modules.split():
            self.file((lib or self.lib)/name/"__init__.py","raise AssertionError('must not import')")

    def easy(self):
        self.dependencies("easyocr numpy cv2 torch torchvision")
        self.file(self.models/"craft_mlt_25k.pth")
        self.file(self.models/"english_g2.pth")
        return python_options([self.prefix],self.env)[0]["easyocr"][0]

    def test_easyocr_missing_model_and_language_selection(self):
        self.dependencies("easyocr numpy cv2 torch torchvision")
        self.file(self.models/"craft_mlt_25k.pth")
        with patch("subprocess.run",side_effect=AssertionError):
            options,missing=python_options([self.prefix],self.env)
            self.assertFalse(options["easyocr"])
            self.assertEqual(missing,["easyocr"])
            for name in ("english_g2.pth","zh_sim_g2.pth"):
                self.file(self.models/name)
            rows=python_options([self.prefix],self.env)[0]["easyocr"]
            self.assertEqual([r["languages"] for r in rows],[["ch_sim","en"],["en"]])
            self.assertNotIn("easyocr",sys.modules)
            self.assertTrue(valid_reference("easyocr",rows[0],VERSION))
            self.assertFalse(valid_reference("rapidocr",rows[0],VERSION))

    def test_environment_priority_and_conda_listing(self):
        self.file(self.root/".conda/environments.txt",str(self.prefix)+"\n")
        other=self.root/"my project/.venv"
        other.mkdir(parents=True)
        with patch("existing._registry_python",return_value=[]):
            roots=list(python_roots(self.root,dict(USERPROFILE=str(self.root)),self.root/"my project"))
        self.assertIn(other,roots)
        self.assertIn(self.prefix,roots)
        self.assertFalse(any(not p.is_absolute() for p in roots))

    def test_loose_packages_must_match_python_abi(self):
        lib=self.root/"engine/packages"
        self.dependencies("rapidocr numpy cv2 onnxruntime",lib)
        for model in (*RAPID_MODELS[0],CLASSIFIERS[0]):
            self.file(lib/"rapidocr/models"/model)
        tag=lib/"numpy-2.dist-info/WHEEL"
        self.file(tag,"Tag: cp313-cp313-win_amd64\n")
        self.assertFalse(python_options([self.prefix,lib],self.env)[0]["rapidocr"])
        self.file(tag,"Tag: cp312-cp312-win_amd64\n")
        s=python_options([self.prefix,lib],self.env)[0]["rapidocr"][0]
        self.assertEqual(s["path"],str(self.exe))
        self.assertEqual(s["library"],str(lib))
        self.assertTrue(valid_reference("rapidocr",s,VERSION))
        self.file(lib/"rapidocr/models"/CLASSIFIERS[0],"")
        self.assertFalse(valid_reference("rapidocr",s,VERSION))
        self.assertFalse(python_options([self.prefix,lib],self.env)[0]["rapidocr"])

    def test_explicit_model_dir_legacy_and_no_replacement(self):
        self.dependencies("rapidocr_onnxruntime numpy cv2 onnxruntime")
        models=self.root/"external"
        for model in (*RAPID_MODELS[-1],CLASSIFIERS[1]):
            self.file(models/model)
        env=dict(self.env,RAPIDOCR_MODEL_DIR=str(models))
        src=python_options([self.prefix],env)[0]["rapidocr"][0]
        self.assertEqual(src["package"],"rapidocr_onnxruntime")
        self.assertEqual(src["models"],str(models))
        inst=Installation(self.root/"app")
        inst.sources["rapidocr"]=src
        inst.save_settings("fixed",["rapidocr"],True)
        inst.package_dir("image").mkdir(parents=True)
        self.assertEqual(inst.estimate(["rapidocr"]),0)
        self.file(models/CLASSIFIERS[1],"changed")
        with patch("setup_core.cached",side_effect=AssertionError),patch("setup_core.transfer",side_effect=AssertionError):
            self.assertRaises(ValueError,inst.install,"rapidocr")
            self.assertFalse(inst.models.exists())

    def test_worker_rejects_changed_binding_before_launch(self):
        src=self.easy()
        inst=Installation(self.root/"app")
        inst.save_settings("fixed",["easyocr"],True)
        cfg=dict(source=dict(src,hashes=["invalid"]),models=src["models"])
        with patch("subprocess.Popen",side_effect=AssertionError):
            self.assertRaises(ValueError,worker.open_reader,inst,"easyocr",cfg)
        cfg["source"]["hashes"]=hashes(src)
        with worker.open_reader(inst,"easyocr",cfg) as r:
            self.assertEqual(r.engine.command[0],str(self.exe))
            self.assertIn("-I",r.engine.command)
            self.assertIn("-S",r.engine.command)

    def test_easy_reader_uses_local_weights_and_disables_downloads(self):
        src=self.easy()
        with patch.dict(sys.modules,{"easyocr":SimpleNamespace(Reader=lambda langs,**kw:(langs,kw))}):
            langs,options=create(src,self.root/"temporary")
        self.assertEqual(langs,["en"])
        self.assertEqual(options["model_storage_directory"],str(self.models))
        self.assertFalse(options["download_enabled"])
        self.assertFalse(options["gpu"])
        for event in ("socket.getaddrinfo","socket.connect","socket.sendto"):
            self.assertRaises(PermissionError,offline,event,())

    def test_umi_location_and_port_detection_never_sends_a_request(self):
        folder=self.root/"Umi-OCR"
        settings=self.file(folder/"UmiOCR-data/.settings","[server]\nport=3124\n")
        with patch("adaptive_ocr.external.HTTPConnection",side_effect=AssertionError):
            self.assertEqual(find_umi(self.root/"app",self.env)["port"],3124)
            self.file(settings,"http.port=6124")
            self.assertEqual(find_umi(self.root/"app",self.env)["port"],6124)
            pre=folder/"UmiOCR-data/.pre_settings"
            self.file(pre,json.dumps({"server_port":43159,"last_pid":999}))
            self.assertEqual(find_umi(self.root/"app",self.env)["port"],43159)
            for value in ("{","null",'{"server_port":false}','{"server_port":65536}'):
                self.file(pre,value)
                self.assertEqual(find_umi(self.root/"app",self.env)["port"],6124)
            self.assertEqual(find_umi(self.root,dict(UMI_OCR_PORT="1333"))["port"],1333)
        self.assertFalse(valid_reference("umi",dict(umi_source(1224),path="http://example.com"),VERSION))
        self.assertRaises(ValueError,umi_source,65536)

    def test_unknown_binding_and_missing_reader_keep_original_settings(self):
        with patch("wizard.recommend",return_value="light"):
            s=Session(self.root/"app",discover=False)
        original=s.install.save_settings("fixed",["windows"],False)
        for name,fields in [("rapidocr",{}),("easyocr",{"option":4}),("umi",{"port":-1})]:
            with self.assertRaises(ValueError):
                s.route("configure",dict(mode="fixed",engines=[name],autoRead=True,**fields))
        self.assertEqual(s.install.settings(),original)
        self.assertFalse(s.install.selected_sources)

    def test_failed_verification_restores_prior_reader(self):
        with patch("wizard.recommend",return_value="light"):
            s=Session(self.root/"app",discover=False)
        old=s.install.save_settings("fixed",["windows"],False)
        with patch.object(s.install,"install",side_effect=RuntimeError("No service")), \
             patch.object(s,"start"):
            s.route("configure",dict(mode="fixed",engines=["umi"],port=1224,autoRead=True))
            s._run(["umi"],None)
        self.assertEqual(s.install.settings(),old)
        self.assertIn("umi",s.failures)
        self.assertFalse(s.install.selected_sources)


class ExistingAdapters(unittest.TestCase):
    def test_rapid_result_formats_without_importing_a_model(self):
        result=SimpleNamespace(txts=("Example",),boxes=[BOX],scores=[.9])
        self.assertEqual(rapid_rows(result),[(BOX,"Example",.9)])
        for obj in (result,([[BOX,"Example",.9]],[.123]),(None,None)):
            r=Pipeline(lambda _:obj,preprocessing=False).run("existing")
            self.assertEqual(r.raw,"" if obj==(None,None) else "Example")
            self.assertIs(r.recognition,obj)
        self.assertRaises(ValueError,rapid_rows,SimpleNamespace(txts=("text",),boxes=[],scores=[]))

    def test_umi_export_without_running_service(self):
        self.assertEqual(parse_ocr_output({"code":100,"data":[ROW]}).text,"Example")
        self.assertEqual(parse_ocr_output({"code":101,"data":"No text"}).text,"")
        self.assertRaises(ValueError,parse_ocr_output,{"code":902,"data":"private message"})

    @unittest.skipUnless(IMAGE,"Image extras")
    def test_borrowed_readers_keep_geometry_and_ownership(self):
        import numpy as np
        class Borrowed:
            def close(self):
                raise AssertionError("Existing engine must remain open")
            def readtext(self,frame,detail,paragraph):
                assert detail==1 and not paragraph
                return [([tuple(np.array(p,dtype=np.int32)) for p in BOX],"Example",np.float32(.9))]
            def __call__(self,frame):
                return SimpleNamespace(txts=["Example"],boxes=np.array([BOX]),scores=[.98])
        image=np.full((30,90,3),255,np.uint8)
        for key,create in (("rapidocr",OCR.rapidocr),("easyocr",OCR.easyocr)):
            with create(Borrowed()) as reader, OCRRouter({key:reader},strategy="adaptive") as router:
                result=reader.read(image,mode="direct")
                self.assertEqual(result.lines[0].box,(1,2,50,12))
                self.assertEqual(router.read(image,kind="text").calls,(key,))

    @unittest.skipUnless(IMAGE,"Image extras")
    def test_fixed_umi_page_retains_timeout_and_does_not_retry_crops(self):
        image=ROOT/"examples/first-page.png"
        for stage in ("服务检查","识别请求"):
            with patch("adaptive_ocr.external.HTTPConnection") as http:
                conn=http.return_value
                if stage=="服务检查":
                    conn.getresponse.side_effect=TimeoutError()
                else:
                    response=SimpleNamespace(status=200,read=lambda limit:b'{"ocr.language":{},"data.format":{}}')
                    conn.getresponse.side_effect=[response,TimeoutError()]
                with OCR.umi() as reader, OCRRouter({"umi-ocr":reader},strategy="adaptive") as router:
                    with self.assertRaisesRegex(RuntimeError,stage):
                        Pipeline(router,correction=False).run(image)
                self.assertEqual([call.args[0] for call in conn.request.call_args_list],
                                 ["GET","GET"] if stage=="服务检查" else ["GET","POST"])

    @unittest.skipUnless(IMAGE,"Image extras")
    def test_transient_umi_option_timeout_rechecks_before_one_image(self):
        import numpy as np
        opts=SimpleNamespace(status=200,read=lambda limit:b'{"data.format":{},"ocr.language":{}}')
        result=SimpleNamespace(status=200,read=lambda limit:b'{"code":101}')
        with patch("adaptive_ocr.external.HTTPConnection") as http:
            conn=http.return_value
            conn.getresponse.side_effect=[TimeoutError(),opts,result]
            self.assertEqual(UmiReader(timeout=4).read_lines(np.zeros((40,80,3),np.uint8)),())
            self.assertEqual([c.args[:2] for c in conn.request.call_args_list],
                             [("GET","/api/ocr/get_options")]*2+[("POST","/api/ocr")])
            self.assertEqual(conn.close.call_count,3)
            self.assertEqual(http.call_args_list[0].kwargs["timeout"],2)
            self.assertLessEqual(http.call_args_list[1].kwargs["timeout"],4)

    def test_umi_cannot_submit_an_image_if_recheck_finds_wrong_service(self):
        with patch("adaptive_ocr.external.HTTPConnection") as http:
            conn=http.return_value
            conn.getresponse.side_effect=[TimeoutError(),SimpleNamespace(status=200,read=lambda n:b'{}')]
            self.assertRaises(ValueError,UmiReader().check)
            self.assertEqual([c.args[0] for c in conn.request.call_args_list],["GET","GET"])

    def test_umi_timeout_identifies_stage_no_retry_or_private_error_text(self):
        from batch_server import BatchJob
        from socket import timeout
        for path,body,stage in (("/api/ocr/get_options",None,"服务检查"),("/api/ocr",b"image","识别请求")):
            with patch("adaptive_ocr.external.HTTPConnection") as http:
                connection=http.return_value
                connection.getresponse.side_effect=timeout("private payload")
                with self.assertRaises(RuntimeError) as raised:
                    UmiReader()._request(path,body)
                self.assertIn(stage,str(raised.exception))
                self.assertNotIn("private payload",str(raised.exception))
                connection.close.assert_called_once()
                self.assertEqual(connection.request.call_count,1)
                # The worker sends only the exception type across its pipe.
                job=object.__new__(BatchJob)
                job.kind="images"
                job.engine="umi"
                job._read=lambda _:dict(error=type(raised.exception).__name__)
                with self.assertRaisesRegex(ValueError,stage):
                    job.process(b"image",".png")

    @unittest.skipUnless(IMAGE,"Image extras")
    def test_umi_protocol_ports_and_no_redirects(self):
        import numpy as np
        frame=np.full((32,100,3),255,np.uint8)
        for port in (0, True, 65536, "1224"):
            self.assertRaises(ValueError,UmiReader,port)
        with patch("adaptive_ocr.external.HTTPConnection") as http:
            response=http.return_value.getresponse.return_value
            response.status=302
            self.assertRaises(RuntimeError,UmiReader().read_lines,frame)
            self.assertEqual(http.return_value.request.call_count,1)
            response.status=200
            response.read.return_value=b'{}'
            self.assertRaises(ValueError,UmiReader().read_lines,frame)
            self.assertTrue(all(c.args[0]=="GET" for c in http.return_value.request.call_args_list))
            options=b'{"ocr.language":{},"data.format":{}}'
            response.read.side_effect=[options,json.dumps(dict(code=100,data=[ROW])).encode(),
                                       options,b'{"code":101}',options,b'{"code":902}']
            with OCR.umi(1888) as reader:
                self.assertEqual(reader.read(frame,mode="direct").raw,"Example")
                self.assertEqual(http.call_args.args,("127.0.0.1",1888))
                call=http.return_value.request.call_args
                self.assertEqual(call.args,("POST","/api/ocr"))
                payload=json.loads(call.kwargs["body"])
                self.assertTrue(base64.b64decode(payload["base64"]).startswith(b"\x89PNG"))
                self.assertEqual(reader.read(frame,mode="direct").raw,"")
                self.assertRaises(RuntimeError,reader.read,frame,mode="direct")
