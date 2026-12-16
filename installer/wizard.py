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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from setup_core import Installation, SCRIPTS, LABELS, ENGINES, ROOT, VERSION
from assets import Cancelled
sys.path.insert(0, str(SCRIPTS))
from adaptive_ocr import __version__, review_english
from adaptive_ocr.selftest import check_installation
from learning import dispatch

FILES = {"/learning.js": ("learning.js", "text/javascript"), "/learning.css": ("learning.css", "text/css"), "/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
         "/app.js": ("app.js", "text/javascript")}
LIMIT = 20*1024*1024


class Session:
    def __init__(self, data, cache=None, models=None):
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.finished = threading.Event()
        self.last = time.monotonic()
        self.active = ""
        self.busy = False
        self.message = ""
        self.result = None
        self.failures = {}
        self.done = []
        self.core = check_installation()
        self.install = Installation(data, cache, models, self.progress, self.cancel.is_set)

    def progress(self, message):
        with self.lock:
            self.message = message

    def status(self):
        with self.lock:
            return dict(version=__version__, ok=self.core['ok'], storage=str(self.install.data),
                        free=shutil.disk_usage(self.install.data).free, active=self.active,
                        ready=[k for k in ENGINES if self.install.is_ready(k)],
                        sizes={k:self.install.estimate([k]) for k in ENGINES},
                        busy=self.busy, message=self.message, done=list(self.done),
                        errors=dict(self.failures), result=self.result)

    def start(self, keys, image=None):
        if not isinstance(keys,list) or not keys or any(k not in ENGINES for k in keys):
            raise ValueError("Select at least one OCR engine")
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate engine")
        if image is not None and (len(keys)!=1 or not self.install.is_ready(keys[0])):
            raise ValueError("Select one installed reader")
        with self.lock:
            if self.busy:
                raise ValueError("A task is already running")
            self.busy = True
            self.result = None
            self.done, self.failures = [], {}
            self.cancel.clear()
            self.message = ""
            threading.Thread(target=self._run,args=(keys,image),daemon=False).start()

    def _run(self, keys, image):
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
                    else:
                        with tempfile.TemporaryDirectory(dir=self.install.data) as tmp:
                            file=Path(tmp)/"input.png"
                            file.write_bytes(image)
                            result=self.install.recognize(key,file)
                            with self.lock:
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
                self.busy=False
                self.active=""
                self.message="cancelled" if self.cancel.is_set() else ""
                self.last=time.monotonic()

    def route(self, action, obj):
        if action.startswith("learning/"):
            with self.lock:
                try:
                    return dispatch(self.install.data,action[9:],obj)
                except sqlite3.Error as exc:
                    raise ValueError("Learning database unavailable / 无法访问学习数据库") from exc
        if action=="state":
            return self.status()
        if action=="estimate":
            keys=obj.get("engines",[])
            if not isinstance(keys,list) or any(k not in ENGINES for k in keys):
                raise ValueError("Invalid engine")
            return dict(bytes=self.install.estimate(keys))
        if action=="install":
            self.start(obj.get('engines'))
        elif action=="image":
            engine, obj = obj
            if len(obj)<24 or not obj.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("PNG required")
            width,height=(int.from_bytes(obj[i:i+4],"big") for i in (16,20))
            if not 0 < width*height <= 16_000_000:
                raise ValueError("Image must contain at most 16 million pixels")
            self.start([engine],obj)
        elif action=="text":
            t=obj.get("text")
            if not isinstance(t,str) or not 0<len(t)<=12000:
                raise ValueError("Use 1 to 12000 characters")
            r=review_english(t)
            return dict(raw=r.raw,text=r.text,flags=len(r.findings))
        elif action=="cancel":
            self.cancel.set()
        elif action=="quit":
            self.cancel.set()
            self.finished.set()
        else:
            raise ValueError("Unknown action")
        return self.status()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def respond(self,content,status=200,mime="application/json"):
        if mime=="application/json":
            content=json.dumps(content,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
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
            if self.path=="/image":
                if not 0<n<=LIMIT or self.headers.get_content_type()!="image/png":
                    raise ValueError("Choose a PNG up to 20 MB")
                key=self.headers.get("X-Engine","")
                result=session.route("image",(key,self.rfile.read(n)))
            else:
                if not 0<=n<=(262144 if self.path=="/learning/import" else 80000) or self.headers.get_content_type()!="application/json":
                    raise ValueError("Invalid request")
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict):
                    raise ValueError("Expected an object")
                result=session.route(self.path[1:],data)
            return self.respond(result)
        except (ValueError,TypeError,OSError,RuntimeError) as exc:
            return self.respond({"error":str(exc)[:240]},400)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=ROOT/"local-data")
    parser.add_argument("--cache",type=Path)
    parser.add_argument("--models",type=Path)
    parser.add_argument("--no-browser",action="store_true")
    args=parser.parse_args()
    if sys.platform!="win32" or sys.version_info[:2]!=(3,13) or sys.maxsize<2**32:
        parser.error("Open Install.cmd in the Windows x64 Full Package")
    args.data.mkdir(parents=True,exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        session=server.session=Session(args.data,args.cache,args.models)
        server.timeout=.5
        server.host="127.0.0.1:"+str(server.server_port)
        server.key=secrets.token_urlsafe(32)
        url="http://"+server.host+"/#"+server.key
        print("Adaptive OCR "+__version__+" | Close with Exit in the setup window.",flush=True)
        print(url,flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            while not session.finished.is_set():
                if not session.busy and time.monotonic()-session.last>300:
                    break
                server.handle_request()
        finally:
            session.cancel.set()


if __name__=="__main__":
    main()
