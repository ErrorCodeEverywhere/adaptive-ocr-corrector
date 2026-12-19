"""External engines stay caller-owned. Image and text stages can run alone."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import (Corrector, ImageResult, OCR, OCRLine, OCRRouter, Pipeline,
                          preprocess_image, postprocess_text)

SAMPLE = "The optional arqument is missing."


class TextOnly(unittest.TestCase):
    def test_postprocess_does_not_resolve_a_reader(self):
        def never(frame):
            raise AssertionError("Unexpected OCR")
        p = Pipeline(engine=never)
        result = p.correct_text(SAMPLE)
        self.assertEqual(result.raw, SAMPLE)
        self.assertEqual(result.text, SAMPLE.replace("arqument", "argument"))
        self.assertTrue(result.review_required)
        self.assertEqual(result.findings[0].raw, "arqument")
        self.assertEqual(list(result.timings_ms), ["postprocess"])
        self.assertEqual(postprocess_text(SAMPLE, protected_spans=[(13,21)]).text, SAMPLE)
        self.assertEqual(Pipeline().correct_text("中文内容 123 V").text, "中文内容 123 V")
        self.assertRaises(ValueError, Pipeline().run, "missing.png")

    def test_borrowed_project_and_original_offsets(self):
        source = "Check the soybean MIS recipe. " + SAMPLE
        with Corrector("demo") as c:
            c.add_term("MISO", context=["soybean"], variants=["MIS"])
            with Pipeline(corrector=c) as p:
                r = p.correct_text(source)
                self.assertEqual(r.text,source.replace(" MIS "," MISO ").replace("arqument","argument"))
                self.assertEqual([source[f.start:f.end] for f in r.findings],["MIS","arqument"])
                self.assertEqual(p.correct_text(source,protected_spans=[(18,21)]).text,
                                 source.replace("arqument","argument"))
            self.assertEqual(c.correct("MIS",context="soybean").text,"MISO")

    def test_unmodified_callback_uses_no_image_dependencies(self):
        received = []
        def reader(path):
            received.append(path)
            return {"text":SAMPLE, "warnings":["uncertain"]}
        out = Pipeline(reader, preprocessing=False).run("custom.pdf")
        self.assertEqual(received,["custom.pdf"])
        self.assertIn("uncertain",out.warnings)
        self.assertEqual(out.text,"The optional argument is missing.")
        self.assertEqual(out.recognition["text"],SAMPLE)
        with self.assertRaisesRegex(RuntimeError, "existing engine"):
            Pipeline(lambda _: (_ for _ in ()).throw(RuntimeError("existing engine")),
                     preprocessing=False).run("anything")

    def test_explicit_learning_only(self):
        with Pipeline(learning=True) as p:
            keep=p.learn("arqument","arqument",cues=["optional"],source="user")
            self.assertEqual(p.correct_text(SAMPLE).text,SAMPLE)
            p.retract(keep)
            self.assertIn("argument", p.correct_text(SAMPLE).text)
            s="Check the soybean MISQ recipe."
            self.assertEqual(p.correct_text(s).text,s)
            token=p.learn("MISQ","MISO",cues=["soybean"],source="user")
            self.assertIn("MISO",p.correct_text(s).text)
            p.retract(token)
            self.assertEqual(p.correct_text(s).text,s)
        self.assertRaises(ValueError,Pipeline().learn,"MISQ","MISO",cues=["soybean"],source="user")

    def test_custom_output_and_disabled_correction(self):
        p=Pipeline(lambda screen: (screen, SAMPLE), preprocessing=False,
                   correction=False, extract_text=lambda value:value[1])
        result=p.run("page")
        self.assertEqual(result.text,SAMPLE)
        self.assertEqual(result.raw,SAMPLE)
        self.assertEqual(result.findings,())
        self.assertRaises(TypeError,Pipeline(lambda x: None,preprocessing=False).run,"page")
        self.assertTrue(Pipeline(lambda x:"",preprocessing=False).run("page").review_required)

    def test_custom_recognizer_and_readtext_can_return_structured_lines(self):
        class Existing:
            def readtext(self, frame):
                return [([[0,0],[4,0],[4,5],[0,5]],"First line",.9), ([],SAMPLE,.8)]
        out=Pipeline(Existing(),preprocessing=False).run("user.png")
        self.assertEqual(out.raw,"First line\n"+SAMPLE)
        self.assertIn("argument",out.text)
        self.assertEqual(out.recognition[0][-1],.9)
        self.assertRaises(TypeError,Pipeline(lambda _:[(None,0,1)], preprocessing=False).run,None)

    def test_text_cli_needs_no_site_packages(self):
        import subprocess
        data=SAMPLE.encode("utf8")
        command=[sys.executable,"-I","-S","-B",str(SCRIPTS/"pipeline.py"),"correct","-"]
        result=json.loads(subprocess.check_output(command,input=data))
        self.assertEqual(result["raw"],SAMPLE)
        self.assertEqual(result["text"],"The optional argument is missing.")
        self.assertEqual(subprocess.check_output(command+["--protect","13","21","--text"],input=data),data)

    def test_external_predictor_and_project_only_path(self):
        class Client:
            def predict(self, path):
                return {"results":[{"label":SAMPLE}]}
        pipeline = Pipeline(Client(), preprocessing=False,
                            extract_text=lambda response:response["results"][0]["label"])
        self.assertEqual(pipeline.run("scanned.pdf").text, "The optional argument is missing.")
        self.assertRaises(ValueError, postprocess_text, SAMPLE, protected_spans=[(-1,5)])


@unittest.skipUnless(all(find_spec(name) for name in ("cv2","PIL","numpy")), "Image extras")
class Images(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame=np.full((36,180,3),255,np.uint8)
        self.frame[6:13,4:165:4]=0
        self.frame[18:25,4:165:4]=0

    def test_prepare_is_independent_and_never_overwrites(self):
        prepared=preprocess_image(self.frame)
        self.assertEqual(prepared.image.shape,(136,424,3))
        self.assertEqual(prepared.plan.source_box((32,32,392,104)),(0,0,180,36))
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/"校对.png"
            prepared.save(out)
            self.assertTrue(out.read_bytes().startswith(b"\x89PNG"))
            self.assertRaises(FileExistsError,prepared.save,out)
        untouched=preprocess_image(self.frame,mode="direct")
        untouched.image[:]=0
        self.assertEqual(int(self.frame[0,0,0]),255)

    def test_no_double_preprocessing_and_one_call(self):
        calls=[]
        def custom(frame):
            calls.append(frame.shape)
            return SAMPLE
        pipeline=Pipeline(engine=custom)
        prepared=pipeline.preprocess(self.frame)
        result=pipeline.run(prepared)
        self.assertEqual(calls,[(136,424,3)])
        self.assertEqual(result.plan,prepared.plan)
        self.assertEqual(result.raw,SAMPLE)
        self.assertIn("argument",result.text)
        self.assertIn("ocr",result.timings_ms)

    def test_prepare_cli_writes_one_new_png_and_no_ocr(self):
        import subprocess
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"prepared.png"
            cmd=[sys.executable, "-I","-B",str(SCRIPTS/"pipeline.py"),"prepare",
                 str(ROOT/"examples/first-page.png"),str(target),"--mode","enlarge"]
            data=json.loads(subprocess.check_output(cmd))
            self.assertEqual(list(data["timings_ms"]),["preprocess"])
            w,h=data["plan"]["source_size"]
            with Image.open(target) as im:
                self.assertEqual(im.size,(2*w+64,2*h+64))
            original=target.read_bytes()
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertEqual(target.read_bytes(),original)

    def test_input_formats_and_temporary_file_cleanup(self):
        import numpy as np
        from PIL import Image
        self.frame[0,0]=(1,2,3)
        for kind in ("png","path","pil","rgb","bgr"):
            received=[]
            def reader(frame):
                received.append(frame)
                if kind=="png":
                    self.assertTrue(frame.startswith(b"\x89PNG"))
                elif kind=="path":
                    self.assertTrue(Path(frame).is_file())
                elif kind=="pil":
                    self.assertEqual(frame.getpixel((0,0)),(3,2,1))
                else:
                    self.assertEqual(tuple(frame[0,0]),(1,2,3) if kind=="bgr" else (3,2,1))
                    frame[:]=0
                return SAMPLE
            p=Pipeline(reader,preprocessing="direct",input_format=kind)
            p.run(self.frame)
            self.assertEqual(len(received),1)
            if kind=="path":
                self.assertFalse(Path(received[0]).exists())
        data=preprocess_image(self.frame,mode="direct").png()
        np.testing.assert_array_equal(preprocess_image(data,mode="direct").image,self.frame)
        gray=Image.new("L",(21,15),140)
        self.assertEqual(preprocess_image(gray,mode="direct").image.shape,(15,21,3))
        self.assertEqual(preprocess_image(np.array(gray),mode="direct").image.shape,(15,21,3))

    def test_line_reader_and_paddle_result(self):
        class Lines:
            def read_lines(self, frame):
                return [OCRLine(SAMPLE, (0,0,30,10))]
        class Predictor:
            def predict(self, *, input):
                return [dict(rec_texts=[SAMPLE],rec_boxes=[[0,0,30,10]],rec_scores=[.9])]
        for engine in (Lines(),Predictor(),OCR(Lines())):
            out=Pipeline(engine).run(self.frame)
            self.assertEqual(out.raw,SAMPLE)
            self.assertIn("argument",out.text)
            self.assertEqual(len(out.recognition.lines),1)

    def test_page_router_is_borrowed_and_retains_evidence(self):
        class Reader:
            def read(self, frame, *, mode):
                return ImageResult(SAMPLE,SAMPLE,None,(),None,True,("check-demo",))
        with OCRRouter({"windows":Reader()}) as router:
            with Pipeline(router) as pipe:
                r=pipe.run(self.frame)
                self.assertEqual(len(r.recognition.regions),1)
                self.assertIn("check-region",r.warnings)
                self.assertTrue(r.review_required)
            self.assertEqual(router.read_page(self.frame).raw,SAMPLE)

    def test_windows_prepare_matches_actual_frame(self):
        frames=[]
        class Lines:
            backend="windows"
            def read_lines(self, image):
                frames.append(image)
                return [OCRLine("Read original text", (0,0,20,20))]
        with OCRRouter({"windows":OCR(Lines())},strategy="adaptive") as router:
            r=router.read(self.frame)
        prepared=preprocess_image(self.frame,mode="windows")
        self.assertEqual(len(frames),1)
        self.assertEqual(prepared.plan,r.readings["windows"].plan)
        self.assertTrue((prepared.image==frames[0]).all())
