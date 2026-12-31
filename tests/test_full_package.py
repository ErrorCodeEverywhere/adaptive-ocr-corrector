"""Portable setup tests. No external network, system changes or engine downloads."""
from pathlib import Path
import hashlib
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"installer"))
import assets
from setup_core import Installation, ENGINES, READERS, LABELS, PROFILES, VERSION
from wizard import Session, FILES

class PortableSelection(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name)
        self.setup = Installation(self.path)

    def test_card_sources_and_model_digests(self):
        self.assertEqual(len(ENGINES), 6)
        self.assertEqual(set(ENGINES) | {"native","rapidocr","easyocr","umi"},set(READERS))
        self.assertEqual(set(READERS),set(LABELS))
        self.assertEqual(set(READERS),set(PROFILES))
        self.assertEqual(len(set(PROFILES.values())),len(READERS))
        for reader in ("rapidocr","easyocr","umi"):
            self.assertNotIn(reader,ENGINES)
            self.assertNotIn(reader,assets.LOCK["models"])
        refs = ROOT/"skills/ocr-context-corrector/references/vision-models.json"
        for key, entry in json.loads(refs.read_bytes()).items():
            for file, expected in entry["sha256"].items():
                spec = assets.LOCK["models"][key][file]
                self.assertEqual(spec["sha256"], expected)
                self.assertIn(entry["revision"], spec["url"])
        for spec in [*assets.LOCK["wheels"].values(),*assets.LOCK["npm"].values(),assets.LOCK["node"]]:
            self.assertGreater(spec["size"],0)
            algo,h=assets.identity(spec)
            self.assertEqual(len(h),hashlib.new(algo).digest_size*2)
            self.assertTrue(spec["url"].startswith("https://"))

    def test_shared_download_count(self):
        self.assertEqual(self.setup.estimate([]),0)
        self.assertEqual(self.setup.estimate(["windows","tess"]), self.setup.estimate(["tess"]))
        self.assertLess(self.setup.estimate(["glm","vl"]),sum(self.setup.estimate([k]) for k in ("glm","vl")))
        self.assertGreater(self.setup.estimate(["glm"]),1400000000)
        self.assertRaises(ValueError,self.setup.estimate,["untrusted"])

    def test_partial_install_is_not_ready(self):
        self.setup.state.mkdir(parents=True)
        record = self.setup.state/"windows.json"
        record.write_text("{}",encoding="utf-8")
        self.assertFalse(self.setup.is_ready("windows"))
        self.setup.package_dir("image").mkdir(parents=True)
        record.write_text(json.dumps(dict(engine="windows",models=str(self.path),version=VERSION)),encoding="utf8")
        self.assertTrue(self.setup.is_ready("windows"))
        self.assertFalse(self.setup.is_ready("tess"))

    def test_install_response_includes_state(self):
        session = Session(self.path)
        with patch.object(session,"start") as start:
            r = session.route("install",{"engines":["windows"]})
        start.assert_called_once_with(["windows"])
        self.assertEqual(r["ready"],[])
        self.assertIn("windows",r["sizes"])
        self.assertTrue(r["ok"])
        self.assertGreater(r["free"],0)

    def test_unknown_inputs(self):
        session = Session(self.path)
        for ids in [[],None,["tess","tess"],["missing"],["windows","other"]]:
            self.assertRaises(ValueError,session.start,ids)
        self.assertRaises(ValueError,session.route,"image",("windows",b"not an image"))
        self.assertRaises(ValueError,session.route,"text",{"text":""})
        self.assertRaises(ValueError,session.route,"text",{"text":"a"*12001})
        self.assertRaises(ValueError,session.route,"other",{})
        self.assertTrue(all((ROOT/"installer"/v[0]).is_file() for v in FILES.values()))

    def test_text_needs_no_installation(self):
        with patch.object(assets.urllib.request,"build_opener",side_effect=AssertionError):
            r = Session(self.path).route("text",{"text":"The optional arqument is missing."})
        self.assertEqual(r["text"],"The optional argument is missing.")
        self.assertFalse(list(self.path.iterdir()))

    def test_failure_is_scoped_to_one_engine(self):
        s = Session(self.path)
        with patch.object(s.install,"install",side_effect=[ValueError("unavailable"),{}]):
            s._run(["paddle","windows"],None)
        self.assertEqual(s.done,["windows"])
        self.assertIn("paddle",s.failures)
        self.assertFalse(s.busy)


class VerifiedDownloads(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder=Path(work.name)
        self.dest=self.folder/"asset"
        self.payload=b"small verified file"
        self.spec={"url":"https://files.pythonhosted.org/fixture","size":len(self.payload),
                   "sha256":hashlib.sha256(self.payload).hexdigest()}

    def request(self, payload, stop=lambda:False):
        response=io.BytesIO(payload)
        response.headers={}
        with patch.object(assets.urllib.request,"build_opener") as get:
            get.return_value.open.return_value=response
            return assets.transfer(self.spec,self.dest,lambda a,b:None,stop)

    def test_verified_reuse_offline(self):
        self.assertEqual(self.request(self.payload),self.dest)
        with patch.object(assets.urllib.request,"build_opener",side_effect=AssertionError):
            assets.transfer(self.spec,self.dest,None,lambda:False)
        self.assertEqual(self.dest.read_bytes(),self.payload)

    def test_hash_mismatch_and_cancellation_do_not_publish(self):
        self.dest.write_bytes(b"previous")
        self.assertRaises(ValueError,self.request,b"x"*len(self.payload))
        self.assertEqual(self.dest.read_bytes(),b"previous")
        self.assertRaises(assets.Cancelled,self.request,self.payload,lambda:True)
        self.assertEqual(list(self.folder.iterdir()),[self.dest])

    def test_reject_unsafe_members(self):
        for path in ("../bad","/path","C:/bad","x/../../escape","dir\\..\\bad","x:stream"):
            self.assertRaises(ValueError,assets.safe_child,self.folder,path)
        package=self.folder/"bad.whl"
        with zipfile.ZipFile(package,"w") as z:
            z.writestr("../outside","blocked")
        self.assertRaises(ValueError,assets.unpack_wheel,package,self.folder/"new")

    def test_refuse_unsupported_sources(self):
        self.spec["url"]="http://example.invalid/bad"
        self.assertRaises(ValueError,self.request,self.payload)

    def test_no_trial_download_on_the_homepage(self):
        for file in ("README.md","README.zh-CN.md"):
            text=(ROOT/file).read_text("utf8")
            self.assertIn("START-HERE.md", text)
            self.assertIn("MITNC-1.0", text)
            self.assertNotIn("-trial.zip", text)
            from test_source_distribution import check_download_targets
            check_download_targets(self, file, text)
            self.assertNotIn("Local candidate",text)
            self.assertNotIn("本地候选版",text)
        guide=(ROOT/"START-HERE.md").read_text("utf8")
        self.assertIn("Install.cmd",guide)
        self.assertIn("examples/first-page.png",guide)
        self.assertIn("separately built portable package",guide)
        for name in ("setup-en","setup-zh-CN","read-en","read-zh-CN"):
            self.assertTrue((ROOT/"installer"/"guide"/(name+".png")).is_file())
        self.assertTrue((ROOT/"examples/first-page.png").is_file())


    def test_cached_model_restored_without_network(self):
        inst=Installation(self.folder/"data",self.folder/"downloads",self.folder/"empty")
        inst.cache.mkdir()
        blob=inst.cache/self.spec["sha256"]
        blob.write_bytes(self.payload)
        with patch.dict(assets.LOCK["models"],{"paddle":{"reader/model":self.spec}}), \
                patch.object(assets.urllib.request,"build_opener",side_effect=AssertionError):
            out=inst._model_folder("paddle")
            self.assertEqual((out/"reader/model").read_bytes(),self.payload)
            self.assertTrue(blob.is_file())

    def test_retry_keeps_the_same_digest(self):
        self.spec['url']='https://huggingface.co/sample/resolve/version/model'
        response=io.BytesIO(self.payload)
        response.headers={}
        with patch.object(assets.urllib.request,"build_opener") as get,patch.object(assets.time,"sleep"):
            get.return_value.open.side_effect=[OSError("502"),response]
            assets.transfer(self.spec,self.dest,lambda a,b:None,lambda:False)
            self.assertEqual(get.return_value.open.call_args.args[0].full_url,self.spec["url"]+"?download=true")
            self.assertEqual(self.dest.read_bytes(),self.payload)

    def test_reopen_reuses_external_models(self):
        inst=Installation(self.folder/"app")
        original=self.folder/"external"
        original.mkdir()
        (original/"sample.bin").write_bytes(self.payload)
        inst.state.mkdir(parents=True)
        inst.package_dir("image").mkdir(parents=True)
        inst.package_dir("vision").mkdir()
        (inst.state/"glm.json").write_text(json.dumps(dict(engine="glm",models=str(original),version=VERSION)),encoding="utf8")
        with patch.dict(assets.LOCK["models"],{"glm":{"sample.bin":self.spec}}), \
                patch.object(assets.urllib.request,"build_opener",side_effect=AssertionError):
            self.assertEqual(inst.estimate(["glm"]),0)
            self.assertEqual(inst._model_folder("glm"),original)
            (original/"sample.bin").write_bytes(b"x"*len(self.payload))
            self.assertRaises(ValueError,inst._model_folder,"glm")
