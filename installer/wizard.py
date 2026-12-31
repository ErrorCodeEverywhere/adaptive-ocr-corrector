"""Portable, user-launched Windows setup. Only a loopback browser may operate it."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import sqlite3
import shutil
import sys
import tempfile
import threading
import time
import webbrowser
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from setup_core import Installation, SCRIPTS, LABELS, ENGINES, READERS, ROOT, VERSION
from setup_core import PREPARATION, processing_history
from existing import REUSE, umi_source
from discovery import valid_reference
from assets import Cancelled
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import __version__, parse_ocr_output, postprocess_text, evaluate_stages
from adaptive_ocr.pipeline import MODES
from adaptive_ocr.selftest import check_installation
from learning import dispatch, project_id, display_name
from adaptive_ocr.batch import plan_batch, score_page, export_batch
from batch_server import BatchJob
from recovery import Recovery, MAX_CHANGES
import project_archive

FILES = {"/learning.js": ("learning.js", "text/javascript"), "/learning.css": ("learning.css", "text/css"), "/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
         "/app.js": ("app.js", "text/javascript")}
LIMIT = 20*1024*1024
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/tiff", "image/bmp", "image/x-ms-bmp", "application/octet-stream"}
FILES.update({"/jobs.js": ("jobs.js","text/javascript"), "/batch.js": ("batch.js","text/javascript"), "/batch.css": ("batch.css","text/css")})
EXPORT_LIMIT = 2*1024*1024


def modest_hardware():
    """Check the CPUs available to this process and physical RAM at startup."""
    cores = getattr(os, "process_cpu_count", os.cpu_count)() or 1
    if os.name == "nt":
        import ctypes
        try:
            kernel = ctypes.windll.kernel32
            mask, system = ctypes.c_size_t(), ctypes.c_size_t()
            if kernel.GetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.byref(mask), ctypes.byref(system)):
                cores = min(cores, bin(mask.value).count("1"))
            stats = (ctypes.c_uint64 * 8)()
            stats[0] = ctypes.sizeof(stats)
            if kernel.GlobalMemoryStatusEx(ctypes.byref(stats)):
                return low_capacity(cores, stats[1], stats[2])
        except (AttributeError, OSError):
            pass
    return cores <= 4


def batch_width(request, modest, cores):
    """Only independent Windows pages may run concurrently. Older callers,
    ordered checkpoints and memory-constrained devices retain one reader."""
    pages=request.get("pages",0)
    if (request.get("parallel") is not True or request.get("kind")!="images"
            or request.get("engine")!="windows" or modest or cores < 6
            or type(pages) is not int or pages < 20):
        return 1
    return 3 if cores>=8 and pages>=36 else 2


def low_capacity(cores, total, available):
    return cores <= 4 or total <= 8*1024**3 or available < 2*1024**3


def recommend(data):
    """Suggest a starting set. The user must still accept the download plan."""
    free = shutil.disk_usage(data).free
    if free < 4_000_000_000 or (os.cpu_count() or 1) < 4:
        return "light"
    if os.name == "nt":
        import ctypes
        import subprocess
        # Optional, local-only information. Never require a vendor utility.
        try:
            stats = (ctypes.c_uint64 * 8)()
            stats[0] = ctypes.sizeof(stats)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stats)) or stats[1] < 8*1024**3:
                return "light"
            gpu = Path(os.environ["SystemRoot"])/"System32/nvidia-smi.exe"
            if stats[1] >= 16*1024**3 and free >= 12_000_000_000 and gpu.is_file():
                info = subprocess.run([str(gpu), "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                                      capture_output=True, timeout=3, creationflags=subprocess.CREATE_NO_WINDOW)
                if info.returncode == 0 and any(int(v) >= 8000 for v in info.stdout.splitlines()):
                    return "vision"
        except (KeyError, OSError, ValueError, subprocess.TimeoutExpired, AttributeError):
            pass
    return "balanced"


class Session:
    def __init__(self, data, cache=None, models=None, *, reuse_from=None, discover=True, low_resource=False):
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.finished = threading.Event()
        self.last = time.monotonic()
        self.active = ""
        self.busy = False
        self.batch = None
        self.batch_pool=()
        self.lanes_in_use=set()
        self.recovery = Recovery(data)
        self.single = None
        self.single_small_text = False
        self.message = ""
        self.result = None
        self.comparison = None
        self.pending_reader = None
        self.failures = {}
        self.done = []
        self.core = check_installation()
        self.install = Installation(data, cache, models, self.progress, self.cancel.is_set)
        self.install.low_resource = low_resource or modest_hardware()
        self.recommended = "light" if self.install.low_resource else recommend(data)
        self.single_idle_seconds = 15 if self.install.low_resource else 90
        self.reuse_from = reuse_from
        if discover:
            self.install.discover(reuse_from)

    def progress(self, message):
        with self.lock:
            self.message = message

    def status(self):
        with self.lock:
            saved = self.install.settings()
            sources = {k:self.install.source(k) for k in READERS}
            choices = [key for key in READERS if key in ENGINES or sources[key]]
            def describe(v):
                return {k:v.get(k) for k in ("kind","path","models","library","package",
                                              "files","languages","location","port")}
            return dict(version=__version__, settings=saved, batch=self.batch is not None,
                        lowResource=self.install.low_resource,
                        alternatives={k:[describe(v) for v in options]
                                      for k,options in self.install.alternatives.items()},
                        incomplete=self.install.incomplete,
                        detected={k:describe(v) for k,v in sources.items()
                                  if isinstance(v,dict) and "path" in v and "kind" in v},
                        previous=self.install.previous_settings,
                        invalidSettings=saved is None and self.install.preferences.exists(),
                        recommended=self.recommended,
                        ok=self.core['ok'], storage=str(self.install.data),
                        free=shutil.disk_usage(self.install.data).free, active=self.active,
                        ready=self.install.ready_engines(),
                        reusable=[k for k in choices if self.install.is_ready(k)],
                        sizes={k:self.install.estimate([k]) for k in choices},
                        busy=self.busy, message=self.message, done=list(self.done),
                        errors=dict(self.failures), result=self.result)

    def start(self, keys, image=None, *, compare=False, project="default", small_text=False):
        if small_text and (compare or keys != ["windows"] or image is None):
            raise ValueError("Select Windows OCR for small text / 小字增强仅适用于固定 Windows OCR")
        if compare and (not isinstance(keys,list) or len(keys)!=1 or keys[0] not in PREPARATION or image is None):
            raise ValueError("Comparison requires a supported fixed reader")
        allowed = (*READERS, "auto") if image is not None else READERS
        if not isinstance(keys,list) or not keys or any(k not in allowed for k in keys):
            raise ValueError("Select at least one OCR engine")
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate engine")
        with self.lock:
            if self.busy:
                raise ValueError("A task is already running")
            if image is not None:
                self.install.require_engine(keys[0])
                if small_text and (self.install.settings() or {}).get("mode") != "fixed":
                    raise ValueError("Select fixed Windows OCR / 请先固定 Windows OCR")
                ready = self.install.ready_engines()
                if compare and (self.install.settings() or {}).get("mode") != "fixed":
                    raise ValueError("Comparison requires a fixed reader")
                if len(keys)!=1 or not ready or (keys[0]!="auto" and keys[0] not in ready):
                    raise ValueError("Select one installed reader")
            else:
                for key in keys:
                    self.install.require_engine(key)
            self.busy = True
            self.result = None
            self.comparison = None
            self.done, self.failures = [], {}
            self.cancel.clear()
            self.message = ""
            worker=threading.Thread(target=self._run,args=(keys,image,compare,project,small_text),daemon=False)
            worker.start()
        # Return fast single-image results on the original request. Never
        # hold the state lock while the worker tries to publish its result.
        if keys==["windows"] and image is not None and not compare:
            worker.join(timeout=.24)

    def release_single(self):
        if self.single:
            self.single.close()
            self.single=None

    def read_windows(self, image, project, small_text=False):
        if self.single and (self.single.project!=project or self.single_small_text != small_text):
            self.release_single()
        if not self.single:
            self.single=BatchJob(self.install,dict(kind="images",engine="windows",
                                 project=display_name(project), small_text=small_text),single=True)
            self.single_small_text = small_text
        result=self.single._read(image)
        self.single.last=time.monotonic()
        if "error" in result:
            raise ValueError("Cannot read image. Check file, size and frame count / 请核对图片格式、大小和帧数 · "+result["error"])
        return result

    def _run(self, keys, image, compare=False, project="default", small_text=False):
        try:
            for key in keys:
                if self.cancel.is_set():
                    break
                with self.lock:
                    self.active=key
                    self.message=""
                try:
                    if image is None:
                        self.install.install(key)
                    elif small_text or (key=="windows" and not compare and
                          (self.install.settings() or {}).get("mode")=="fixed"):
                        result=self.read_windows(image,project,small_text)
                        with self.lock:
                            self.result=result
                    else:
                        with tempfile.TemporaryDirectory(dir=self.install.data) as tmp:
                            file=Path(tmp)/"input.img"
                            file.write_bytes(image)
                            if compare:
                                result=self.install.worker("compare",self.install.config(key),file)
                            elif key in PREPARATION and (self.install.data/"processing.sqlite3").is_file():
                                cfg = dict(self.install.config(key), processing_project=project)
                                result=self.install.worker("read",cfg,file)
                            else:
                                result=self.install.recognize(key,file)
                            with self.lock:
                                sample = result.pop("sample", None)
                                if compare and sample:
                                    token = secrets.token_hex(16)
                                    self.comparison = (token, project, key, sample)
                                    result["trial"] = dict(id=token, project=display_name(project),
                                                           profile=sample["profile"], reader=key)
                                self.result = result
                    with self.lock:
                        self.done.append(key)
                except Cancelled:
                    self.cancel.set()
                    break
                except Exception as exc:
                    with self.lock:
                        self.failures[key]=str(exc)[:400] or type(exc).__name__
        finally:
            with self.lock:
                if self.finished.is_set():
                    self.release_single()
                if self.pending_reader is not None:
                    previous, proposed, existed = self.pending_reader
                    self.pending_reader = None
                    self.install.selected_sources.clear()
                    if (self.failures or self.cancel.is_set()) and self.install.settings()==proposed:
                        try:
                            if previous:
                                self.install.save_settings(previous["mode"],previous["engines"],previous["autoRead"])
                            elif not existed:
                                self.install.preferences.unlink(missing_ok=True)
                        except OSError:
                            self.failures[key]="Could not restore previous settings / 无法恢复上次设置"
                self.busy=False
                self.active=""
                self.message="cancelled" if self.cancel.is_set() else ""
                self.last=time.monotonic()

    def processing(self, action, obj):
        project = project_id(obj.get("project","default"))
        reader = obj.get("reader","windows")
        history = processing_history(self.install.data, project, reader)
        if action == "confirm":
            if (not self.comparison or not self.result or
                    self.comparison[:3] != (obj.get("id"),project,reader)):
                raise ValueError("Repeat comparison in this project / 请在当前项目重新对照")
            # Only accept the readings generated by this session. The browser supplies no scores.
            pair = self.result["pair"]
            history._record(**self.comparison[3], baseline=self.result["text"],
                            direct=pair["direct"], prepared=pair["prepared"],
                            reference=obj.get("reference"))
            self.comparison = None
            self.result.pop("trial",None)
        elif action == "undo":
            history.retract(obj.get("id"))
        elif action == "pause":
            history.pause(obj.get("value"))
        elif action != "list":
            raise ValueError("Unknown processing action")
        return history.snapshot()

    def end_batch(self):
        with self.lock:
            if self.batch is not None:
                self.batch.stopping = True
                if not self.batch.running:
                    for reader in self.batch_pool:
                        reader.close()
                    self.batch_pool=()
                    self.batch = None
                    self.busy = False

    def batch_action(self, action, obj):
        if action=="batch/plan":
            names, refs = obj["names"], obj.get("references",[])
            if not isinstance(names,list) or not isinstance(refs,list):
                raise ValueError("Invalid file list")
            return plan_batch(names,kind=obj["kind"],references=refs)
        if action=="batch/score":
            return score_page(obj,obj.get("reference"))
        if action=="batch/export":
            return export_batch(obj["items"],obj["format"])
        with self.lock:
            if action=="batch/open":
                if self.busy:
                    raise ValueError("Wait for the current task / 请等当前任务结束")
                self.release_single()
                width=batch_width(obj,self.install.low_resource,
                                  getattr(os,"process_cpu_count",os.cpu_count)() or 1)
                # Build readers lazily. Each lane owns its pipes, process,
                # request watchdog and result. No model is shared across lanes.
                self.batch_pool=tuple(BatchJob(self.install,obj) for _ in range(width))
                if width>1:
                    for reader in self.batch_pool:
                        reader.low_resource=True  # cap nested OpenCV / BLAS threads
                self.batch=self.batch_pool[0]
                self.busy = True
                return dict(token=self.batch.token,lanes=width)
            job=self.batch
            if not job or obj.get("token")!=job.token:
                raise ValueError("Batch expired / 批次已结束，请继续或重试")
            if action=="batch/end":
                self.end_batch()
                return {}
            lane=obj.get("lane",0)
            if (action!="batch/item" or job.stopping or type(lane) is not int
                    or not 0<=lane<len(self.batch_pool) or lane in self.lanes_in_use):
                raise ValueError("Batch unavailable / 批次不可用")
            if len(self.batch_pool)>1 and (obj.get("review") or {}).get("checkpoint") is not None:
                raise ValueError("Autosave requires sequential processing / 自动保存需按顺序处理")
            reader=self.batch_pool[lane]
            self.lanes_in_use.add(lane)
            job.running=True
        try:
            try:
                page=reader.process(obj["data"],obj.get("extension"))
            except (ValueError, OSError, TypeError, RuntimeError) as exc:
                # A bad page is a batch result, not a failure of the session.
                page=dict(status="error",error=str(exc)[:300])
            if "review" not in obj:
                return page
            return reader.finish_page(page,obj["review"],self.recovery)
        finally:
            with self.lock:
                self.lanes_in_use.remove(lane)
                job.running=bool(self.lanes_in_use)
                job.last=time.monotonic()
                if job.stopping:
                    self.end_batch()

    def configure(self, obj):
        from setup_core import validate_settings
        keys=obj.get("engines")
        requested=validate_settings(obj.get("mode"),keys,obj.get("autoRead"))
        previous=self.install.settings()
        existed=self.install.preferences.exists()
        if existed and previous is None and any(k in REUSE for k in keys):
            raise ValueError("Repair invalid settings before binding an existing reader")
        if "port" in obj:
            if keys!=["umi"] or requested["mode"]!="fixed":
                raise ValueError("A local port requires fixed Umi-OCR")
            self.install.selected_sources["umi"]=umi_source(obj["port"])
        if "option" in obj:
            options=self.install.alternatives.get(keys[0],[])
            index=obj["option"]
            if (requested["mode"]!="fixed" or type(index) is not int or
                    not 0<=index<len(options) or keys[0] not in ("easyocr","rapidocr")):
                raise ValueError("Scan for existing readers again / 请重新检测")
            self.install.selected_sources[keys[0]]=options[index]
        for k in keys:
            if k in (*REUSE,"native"):
                source=self.install.source(k)
                if not source or not valid_reference(k,source,VERSION):
                    raise ValueError("Existing OCR unavailable / 未找到可用的本机引擎，请重新检测")
        missing=[k for k in keys if not self.install.is_ready(k) or k in self.install.selected_sources]
        if obj.get("reuseOnly") is True:
            if not all(self.install.source(k) for k in missing):
                raise ValueError("Reader unavailable. Rescan local readers. / 请重新检测本机引擎")
            if self.install.estimate(missing):
                raise ValueError("Offline components missing / 缺少离线组件，未下载")
        self.install.save_settings(requested["mode"],keys,requested["autoRead"])
        self.result = None
        self.failures, self.done = {}, []
        if missing:
            if any(k in REUSE for k in keys):
                self.pending_reader = (previous,requested,existed)
            self.start(missing)
        else:
            self.install.selected_sources.clear()
        return self.status()

    def route(self, action, obj):
        if action=="recovery/status":
            return self.recovery.status()
        if action=="recovery/discard":
            return self.recovery.discard(obj["revision"])
        if action=="recovery/update":
            return self.recovery.update(obj)
        if action.startswith("batch/"):
            return self.batch_action(action,obj)
        if action.startswith("processing/"):
            with self.lock:
                if self.busy and action != "processing/list":
                    raise ValueError("Wait for OCR / 请等识别结束")
                try:
                    return self.processing(action[11:],obj)
                except sqlite3.Error as exc:
                    raise ValueError("Cannot access processing history / 无法访问处理记录") from exc
        if action == "evaluate":
            keys = ("direct", "prepared") if "direct" in obj else ("raw", "reading", "general", "project")
            stages = {k: obj[k] for k in keys if k in obj}
            return evaluate_stages(stages, obj.get("reference")).to_dict()
        if action.startswith("learning/"):
            with self.lock:
                if self.batch and action not in ("learning/list","learning/review"):
                    raise ValueError("Pause the batch before editing / 请先暂停批处理")
                try:
                    if action=="learning/backup":
                        return project_archive.backup(self.install.data,obj["project"])
                    if action=="learning/restore":
                        return project_archive.restore(self.install.data,obj["project"],obj["backup"])
                    return dispatch(self.install.data,action[9:],obj)
                except sqlite3.Error as exc:
                    raise ValueError("Learning database unavailable / 无法访问学习数据库") from exc
        if action=="state":
            return self.status()
        if action == "import-ocr":
            content = obj.get("content")
            if not isinstance(content, str) or len(content.encode("utf8")) > EXPORT_LIMIT:
                raise ValueError("Choose an export up to 2 MiB / 请选择不超过 2 MiB 的文件")
            doc = parse_ocr_output(content, format=obj.get("format"), text_path=obj.get("textPath"))
            if not doc.text.strip() or len(doc.text) > 12000 or "\0" in doc.text:
                raise ValueError("Expected 1–12000 characters / 识别文字须为 1 至 12000 个字符")
            return dict(text=doc.text, lines=len(doc.lines) or len(doc.text.splitlines()),
                        review=doc.review_required, warnings=doc.warnings)
        if action == "rescan":
            with self.lock:
                if self.busy:
                    raise ValueError("Wait for the current task / 请等当前任务结束")
                self.release_single()
                self.install.discover(self.reuse_from)
                return self.status()
        if action == "configure":
            with self.lock:
                if self.busy:
                    raise ValueError("A task is already running")
                try:
                    self.release_single()
                    return self.configure(obj)
                except Exception:
                    self.install.selected_sources.clear()
                    raise
        if action=="estimate":
            keys=obj.get("engines",[])
            if not isinstance(keys,list) or any(k not in READERS for k in keys):
                raise ValueError("Invalid engine")
            return dict(bytes=self.install.estimate([k for k in keys if not self.install.is_ready(k)]))
        if action=="install":
            self.start(obj.get('engines'))
        elif action in ("image","prepare","compare","small-text","verify-ids"):
            project = project_id(obj[2]) if len(obj)==3 else "default"
            engine, obj = obj[:2]
            # Check bounded headers here. Decode and validate frames only in the image worker.
            if not 0 < len(obj) <= LIMIT:
                raise ValueError("Choose an image up to 20 MiB / 图片不得超过 20 MiB")
            if obj.startswith(b"\x89PNG\r\n\x1a\n"):
                if len(obj)<24 or not 0<int.from_bytes(obj[16:20],"big")*int.from_bytes(obj[20:24],"big")<=16_000_000:
                    raise ValueError("Image must contain at most 16 million pixels")
            elif not (obj.startswith((b"\xff\xd8\xff",b"BM",b"II*\0",b"MM\0*"))
                      or (obj.startswith(b"RIFF") and obj[8:12]==b"WEBP")):
                raise ValueError("Choose PNG, JPEG, BMP, WebP or TIFF / 请选择支持的图片格式")
            if action == "prepare":
                if engine not in MODES:
                    raise ValueError("Unknown preprocessing mode")
                with self.lock:
                    if self.busy:
                        raise ValueError("Wait for the current task / 请等当前任务结束")
                    self.busy = True
                    self.cancel.clear()
                try:
                    with tempfile.TemporaryDirectory(dir=self.install.data) as tmp:
                        source, output = Path(tmp)/"input.img", Path(tmp)/"prepared.png"
                        source.write_bytes(obj)
                        plan = self.install.preprocess(engine, source, output)
                        return plan, output.read_bytes()
                finally:
                    with self.lock:
                        self.busy=False
                        self.last=time.monotonic()
            if action == "compare":
                self.start([engine],obj,compare=True,project=project)
            elif action in ("small-text","verify-ids"):
                self.start([engine],obj,project=project,small_text="verify" if action=="verify-ids" else True)
            elif engine in PREPARATION:
                self.start([engine],obj,project=project)
            else:
                self.start([engine],obj)
        elif action=="text":
            t=obj.get("text")
            if not isinstance(t,str) or not 0<len(t)<=12000:
                raise ValueError("Use 1 to 12000 characters")
            r=postprocess_text(t)
            return dict(raw=r.raw,text=r.text,flags=len(r.findings))
        elif action=="cancel":
            self.cancel.set()
        elif action=="quit":
            self.cancel.set()
            self.end_batch()
            return {"closing":True}
        else:
            raise ValueError("Unknown action")
        return self.status()


def read_export_rows(stream, size):
    """Never buffer a whole batch request or read beyond its HTTP boundary."""
    if not 0<size<=64*1024*1024:
        raise ValueError("Invalid batch export size")
    while size:
        line=stream.readline(size)
        if not line or not line.endswith(b"\n"):
            raise ValueError("Incomplete batch export")
        size-=len(line)
        yield json.loads(line)


def read_batch_request(stream, size, header_size):
    """Optional UTF-8 review metadata, then the original file, within one request."""
    if not (0 <= header_size <= 128*1024 and 0 < size-header_size <= LIMIT):
        raise ValueError("Empty or oversized file / 文件为空或过大")
    obj={}
    if header_size:
        meta=json.loads(stream.read(header_size))
        if not isinstance(meta,dict):
            raise ValueError("Invalid page metadata")
        obj["review"]=meta
    obj["data"]=stream.read(size-header_size)
    if len(obj["data"])!=size-header_size:
        raise ValueError("Incomplete page")
    return obj


class SetupServer(ThreadingHTTPServer):
    # Browsers open several connections at once for the local UI. Allow for
    # those bursts even when the controller is scheduled on a busy CPU.
    request_queue_size = 32


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def respond(self,content,status=200,mime="application/json",plan=None):
        if mime=="application/json":
            content=json.dumps(content,ensure_ascii=False).encode()
        self.send_headers(len(content),status,mime,plan)
        self.wfile.write(content)

    def send_headers(self,length,status=200,mime="application/octet-stream",plan=None):
        self.send_response(status)
        self.send_header("Content-Type",mime if mime in ("image/png","application/octet-stream") else mime+"; charset=utf-8")
        if plan is not None:
            self.send_header("X-Image-Plan",json.dumps(plan))
        self.send_header("Content-Length",str(length))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()

    def do_GET(self):
        if self.headers.get("Host") == self.server.host and self.path == "/favicon.ico":
            return self.respond(b"", 204, "image/x-icon")
        if self.headers.get("Host")!=self.server.host or self.path not in FILES:
            self.respond({},404)
            return
        file,mime=FILES[self.path]
        self.respond((HERE/file).read_bytes(),mime=mime)

    def do_POST(self):
        if (self.headers.get("Host")!=self.server.host
                or self.headers.get("Origin")!="http://"+self.server.host
                or not secrets.compare_digest(self.headers.get("X-Setup","").encode(),self.server.key.encode())):
            return self.respond({"error":"Open the window launched by setup."},403)
        session=self.server.session
        session.last=time.monotonic()
        try:
            n=int(self.headers.get("Content-Length","-1"))
            if self.path=="/recovery/save":
                if self.headers.get_content_type()!="application/octet-stream":
                    raise ValueError("Expected a batch file")
                return self.respond(session.recovery.save(self.rfile,n,self.headers.get("X-Revision","")))
            if self.path=="/recovery/open":
                if n!=0:
                    raise ValueError("Unexpected recovery request")
                return session.recovery.download(self.headers.get("X-Revision"),self.send_headers,self.wfile.write)
            if self.path=="/batch/export" and self.headers.get_content_type()=="application/x-ndjson":
                result=export_batch(read_export_rows(self.rfile,n),self.headers.get("X-Export-Format"))
                return self.respond(result,mime="application/octet-stream")
            if self.path=="/batch/item":
                if self.headers.get_content_type()!="application/octet-stream":
                    raise ValueError("Invalid batch file")
                obj=read_batch_request(self.rfile,n,int(self.headers.get("X-Review-Bytes","0")))
                obj.update(token=self.headers.get("X-Batch"),extension=self.headers.get("X-Extension"),
                           lane=int(self.headers.get("X-Batch-Lane","0")))
                result=session.route("batch/item",obj)
            elif self.path in ("/image","/prepare"):
                if not 0<n<=LIMIT or self.headers.get_content_type() not in IMAGE_TYPES:
                    raise ValueError("Choose one image up to 20 MiB")
                if self.path=="/prepare":
                    mode=self.headers.get("X-Mode","auto")
                    plan, data=session.route("prepare",(mode,self.rfile.read(n)))
                    return self.respond(data,mime="image/png",plan=plan)
                key=self.headers.get("X-Engine","")
                action = "compare" if self.headers.get("X-Compare-Direct") == "1" else "image"
                if self.headers.get("X-Small-Text") in ("1","verify"):
                    if action == "compare":
                        raise ValueError("Run a comparison separately")
                    action = "verify-ids" if self.headers["X-Small-Text"]=="verify" else "small-text"
                project = unquote(self.headers.get("X-Project","default"), errors="strict")
                result=session.route(action,(key,self.rfile.read(n),project))
            else:
                maximum = {"/import-ocr": 3*EXPORT_LIMIT, "/learning/import": 262144,
                           "/learning/restore": project_archive.LIMIT+4096,
                           "/batch/plan": 4*1024*1024, "/batch/score": 400000,
                           "/batch/export": 64*1024*1024,
                           "/recovery/update": MAX_CHANGES,
                           "/evaluate": 400000}.get(self.path, 80000)
                if not 0<=n<=maximum or self.headers.get_content_type()!="application/json":
                    raise ValueError("Invalid request")
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict):
                    raise ValueError("Expected an object")
                result=session.route(self.path[1:],data)
                if self.path=="/batch/export":
                    return self.respond(result,mime="application/octet-stream")
            if self.path=="/quit":
                # The server runs daemon request handlers. Acknowledge the last
                # request before letting the main thread close its listener.
                try:
                    self.respond(result)
                    self.wfile.flush()
                finally:
                    session.finished.set()
                return
            return self.respond(result)
        except (ValueError,TypeError,OSError,RuntimeError,KeyError,OverflowError,AttributeError) as exc:
            return self.respond({"error":str(exc)[:240]},400)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=ROOT/"local-data")
    parser.add_argument("--cache",type=Path)
    parser.add_argument("--models",type=Path)
    parser.add_argument("--reuse-from",type=Path,help="Also check this previous installation or local-data folder")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--low-resource",action="store_true",help="Limit worker threads and release idle single-page OCR sooner")
    args=parser.parse_args()
    if sys.platform!="win32" or sys.version_info[:2]!=(3,13) or sys.maxsize<2**32:
        parser.error("Open Install.cmd in the Windows x64 package")
    args.data.mkdir(parents=True,exist_ok=True)
    with SetupServer(("127.0.0.1",0),Handler) as server:
        session=server.session=Session(args.data,args.cache,args.models,reuse_from=args.reuse_from,
                                       low_resource=args.low_resource)
        server.timeout=.5
        server.host="127.0.0.1:"+str(server.server_port)
        server.key=secrets.token_urlsafe(32)
        url="http://"+server.host+"/#"+server.key
        print("Adaptive OCR Corrector v"+__version__+
              " | Close with Exit in the setup window.",flush=True)
        print(url,flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            while not session.finished.is_set():
                with session.lock:
                    if session.batch and not session.batch.running and time.monotonic()-session.batch.last>90:
                        session.end_batch()
                    if session.single and not session.busy and time.monotonic()-session.single.last>session.single_idle_seconds:
                        session.release_single()
                if not session.busy and time.monotonic()-session.last>300:
                    break
                server.handle_request()
        finally:
            session.cancel.set()
            session.end_batch()
            with session.lock:
                if not session.busy:
                    session.release_single()


if __name__=="__main__":
    main()
