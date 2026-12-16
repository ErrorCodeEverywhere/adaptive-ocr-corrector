"""Install only selected OCR backends into the extracted application folder."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

from assets import (BASE, HERE, LOCK, VISION, Cancelled, cached, digest, identity, matches,
                    safe_child, transfer, trusted_binary, unpack_npm, unpack_wheel)

ROOT = HERE.parent
SCRIPTS = ROOT/"skills/ocr-context-corrector/scripts"
ENGINES = ("windows", "tess", "paddle", "glm", "qwen", "vl")
LABELS = dict(windows="Windows OCR", tess="Tesseract.js", paddle="PP-OCRv5",
              glm="GLM-OCR", qwen="Qwen3-VL-2B", vl="PaddleOCR-VL-1.8")
PROFILES = dict(windows="windows", tess="tesseract-js", paddle="paddle", glm="glm-ocr",
                qwen="qwen3-vl", vl="paddleocr-vl")
VERSION = digest(HERE/"downloads.json")[:12]


def components(engine):
    if engine not in ENGINES:
        raise ValueError("Unknown engine")
    return ["image"] + (["vision"] if engine in VISION else
                        [engine] if engine in ("tess","paddle") else [])


def wheels(group):
    return {k:v for k,v in LOCK["wheels"].items() if
            (k in BASE if group=="image" else
             k=="zstandard" if group=="vision" else k not in BASE and k!="zstandard")}


def packages(group):
    if group=="tess":
        return {"node.exe": LOCK["node"], **LOCK["npm"]}
    spec = wheels(group)
    if group=="vision":
        spec["featcode.exe"] = LOCK["runtime"]["feature"]
    return spec


def child_env(data):
    env = dict(os.environ, PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK="True", HF_HUB_OFFLINE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="4")
    for key in ("PADDLE_HOME","PADDLE_PDX_CACHE_HOME","HF_HOME","MODELSCOPE_CACHE","XDG_CACHE_HOME","MPLCONFIGDIR"):
        env[key]=str(data/"cache"/key)
    return env


def run(cmd, **kw):
    return subprocess.run(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                          capture_output=True, **kw)


class Installation:
    def __init__(self, data, cache=None, model_dir=None, progress=None, cancelled=None):
        self.data = Path(data).resolve()
        self.cache = Path(cache).resolve() if cache else self.data/"downloads"
        self.explicit = model_dir is not None
        self.existing = Path(model_dir).resolve() if model_dir else ROOT/"models"
        self.progress = progress or (lambda msg: None)
        self.cancelled = cancelled or (lambda: False)
        self.state = self.data/"state"/VERSION
        self.models = self.data/"models"

    def is_ready(self, key):
        record=self.state/(key+".json")
        if not record.is_file() or not all(self.package_dir(g).is_dir() for g in components(key)):
            return False
        try:
            cfg=json.loads(record.read_bytes())
            models=Path(cfg["models"])
            return (cfg["engine"]==key and cfg["version"]==VERSION and
                    all((models/n).is_file() and (models/n).stat().st_size==e["size"]
                        for n,e in LOCK["models"].get(key,{}).items()))
        except (OSError,ValueError,TypeError,KeyError):
            return False

    def package_dir(self, group):
        return self.data/"packages"/(group+"-"+VERSION)

    def check_cancel(self):
        if self.cancelled():
            raise Cancelled

    def _available_models(self, key):
        # Reopening Install.cmd without --models should retain the folder
        # that was verified previously, even when it is outside the app.
        if not self.explicit and self.is_ready(key):
            try:
                return Path(json.loads((self.state/(key+".json")).read_bytes())["models"])
            except (OSError,ValueError,TypeError,KeyError):
                pass
        return self.existing

    def estimate(self, keys):
        groups = set(g for k in keys for g in components(k))
        size = 0
        for g in groups:
            if self.package_dir(g).is_dir():
                continue
            size += sum(item["size"] for item in packages(g).values()
                        if not (self.cache/identity(item)[1]).is_file())
            if g=="vision":
                size += 16_000_000
        for k in set(keys):
            available=self._available_models(k)
            for name, entry in LOCK["models"].get(k,{}).items():
                if not any((d/name).is_file() and (d/name).stat().st_size==entry["size"]
                           for d in (available, self.models)):
                    if not (self.cache / identity(entry)[1]).is_file():
                        size += entry["size"]
        return size

    def _asset(self, k, spec):
        self.check_cancel()
        self.progress("Download / 下载  "+k)
        return cached(self.cache,spec,lambda a,b:None,self.cancelled)

    def _runtime(self, stage, files):
        probe = stage/"featcode.exe"
        shutil.copyfile(files["featcode.exe"],probe)
        trusted_binary(probe,("Hugging Face",))
        result=run([str(probe)],cwd=stage,timeout=30,check=True)
        code=result.stdout.decode("ascii").strip()
        if not re.fullmatch("[A-Za-z0-9_-]{1,32}",code):
            raise ValueError("Unexpected CPU feature code")
        runtime=LOCK['runtime']
        url=f"{runtime['base']}/vulkan/{code}/llama-app.exe.zst"
        self.progress("Vulkan runtime / 本地运行程序  "+code)
        pin=runtime["pinned"].get(code)
        if pin:
            source=self._asset("llama.exe.zst",{"url":url,"sha256":pin["sha256"]})
        else:
            # The CPU-specific build is selected by the signed vendor probe.
            # Its unpacked executable must pass Authenticode before use.
            source=stage/"runtime.zst"
            import urllib.request
            from assets import HTTPSOnly
            with urllib.request.build_opener(HTTPSOnly).open(url,timeout=60) as response, source.open("xb") as out:
                for block in iter(lambda:response.read(524288),b''):
                    self.check_cancel()
                    if out.tell()+len(block)>256*1024**2:
                        raise ValueError("Unexpected runtime size")
                    out.write(block)
        target=stage/"llama.exe"
        cmd=[sys.executable,"-I","-B","-X","utf8",str(HERE/"worker.py"),"unpack",str(stage),str(source)]
        if run(cmd,timeout=90).returncode:
            raise ValueError("Could not decompress the signed runtime")
        if pin and digest(target)!=pin['exe']:
            raise ValueError("Runtime checksum mismatch")
        trusted_binary(target,("Hugging Face",))
        if not pin:
            source.unlink()
        probe.unlink()

    def _component(self, group):
        dest = self.package_dir(group)
        if dest.is_dir():
            return
        dest.parent.mkdir(parents=True,exist_ok=True)
        entries=packages(group)
        with ThreadPoolExecutor(4) as pool:
            jobs={k:pool.submit(self._asset,k,v) for k,v in entries.items()}
            files={k:j.result() for k,j in jobs.items()}
        self.check_cancel()
        with tempfile.TemporaryDirectory(dir=dest.parent,prefix=".staging-") as d:
            stage=Path(d)/"new"
            stage.mkdir()
            if group=="tess":
                node=stage/"node.exe"
                shutil.copyfile(files["node.exe"],node)
                trusted_binary(node, ("OpenJS Foundation","Node.js Foundation"))
                for name in LOCK['npm']:
                    self.check_cancel()
                    self.progress("Tesseract.js  "+name.split("/")[-1])
                    unpack_npm(files[name],safe_child(stage,name))
            else:
                for name in wheels(group):
                    self.check_cancel()
                    self.progress("Install / 安装  "+name)
                    unpack_wheel(files[name],stage)
                if group=="vision":
                    self._runtime(stage,files)
            self.check_cancel()
            stage.rename(dest)

    def _model_folder(self, key):
        pairs=LOCK['models'].get(key,{})
        if not pairs:
            return self.models
        available=self._available_models(key)
        if available != self.models and all((available/name).is_file() for name in pairs):
            self.progress("Verifying existing models / 核验已有模型")
            if all(matches(available/name,spec) for name,spec in pairs.items()):
                return available
            raise ValueError("Existing model verification failed. Check the selected folder.")
        for name,spec in pairs.items():
            self.check_cancel()
            self.progress("Model / 模型  "+name)
            def status(done,total):
                self.progress(f"{name}  {done/1e6:.1f} / {total/1e6:.1f} MB")
            target = safe_child(self.models,name)
            if matches(target,spec):
                continue
            cached_file = self.cache / identity(spec)[1]
            if matches(cached_file,spec):
                target.parent.mkdir(parents=True,exist_ok=True)
                with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
                    copy=Path(tmp)/"verified"
                    shutil.copyfile(cached_file,copy)
                    if not matches(copy,spec):
                        raise ValueError("Cached model changed while copying")
                    copy.replace(target)
            else:
                transfer(spec,target,status,self.cancelled)
        return self.models

    def install(self,key):
        if os.name!="nt" or sys.version_info[:2]!=(3,13) or sys.maxsize<2**32:
            raise ValueError("Use the bundled Windows x64 Python 3.13 runtime")
        groups=components(key)
        self.data.mkdir(parents=True,exist_ok=True)
        needed=self.estimate([key])
        # Allow additional room for expanded libraries and staging files.
        reserve=sum({"image":280,"tess":260,"paddle":1200,"vision":150}[g]*10**6
                    for g in groups if not self.package_dir(g).is_dir())
        if shutil.disk_usage(self.data).free < needed+reserve+33554432:
            raise ValueError("Insufficient free space / 磁盘剩余空间不足")
        for group in groups:
            self._component(group)
        models=self._model_folder(key)
        self.check_cancel()
        self.progress("Verifying OCR / 实际读图验证  "+LABELS[key])
        config={"engine":key,"models":str(models),"version":VERSION}
        probe=self.worker("probe",config)
        if "adaptive" not in probe["text"].lower() and "example" not in probe["text"].lower():
            raise ValueError("Unexpected OCR self-test result")
        self.state.mkdir(exist_ok=True,parents=True)
        dest=self.state/(key+".json")
        with tempfile.NamedTemporaryFile(dir=self.state,delete=False,mode="w",encoding="utf8") as f:
            json.dump(config,f)
            temp=Path(f.name)
        temp.replace(dest)
        return probe

    def worker(self,action,config,image=None):
        key=config["engine"]
        if key not in ENGINES or config["version"]!=VERSION:
            raise ValueError("Unknown or stale OCR configuration")
        cmd=[sys.executable,"-I","-B","-X","utf8",str(HERE/"worker.py"),action,str(self.data),key,config["models"]]
        if image:
            cmd.append(str(image))
        r=run(cmd,cwd=ROOT,timeout=240,env=child_env(self.data))
        if r.returncode:
            lines=r.stderr.decode('utf-8','replace').splitlines()
            raise RuntimeError((lines[-1] if lines else "Failed to start OCR")[:420])
        return json.loads(r.stdout)

    def recognize(self,key,image):
        components(key)
        cfg=json.loads((self.state/(key+".json")).read_bytes())
        if cfg.get("engine")!=key:
            raise ValueError("Wrong engine")
        return self.worker("read",cfg,image)
