"""One in-memory job per portable wizard. Never open a browser-supplied path."""
import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import threading
import time

from adaptive_ocr import parse_ocr_output
from adaptive_ocr.batch import IMAGE_BYTES, TEXT_BYTES, TEXT, score_page
from learning import project_id, display_name, review
from setup_core import HERE, ROOT, child_env


class BatchJob:
    def __init__(self, installation, options, *, single=False):
        self.data = installation.data
        self.low_resource = installation.low_resource
        self.single=single
        self.small_text = single and options.get("small_text",False)
        if self.small_text is not False and self.small_text is not True and self.small_text != "verify":
            raise ValueError("Unknown small text option")
        self.project = project_id(options.get("project","default"))
        self.closed_catalog = options.get("closed_catalog",False)
        self.kind = options.get("kind")
        if self.kind not in ("images","text") or type(self.closed_catalog) is not bool:
            raise ValueError("Invalid batch options")
        self.engine = None
        if self.kind=="images":
            settings=installation.settings()
            if not settings or not installation.ready_engines():
                raise ValueError("Choose an installed reader / 请先设置已有引擎")
            self.engine = "auto" if settings["mode"]=="auto" else settings["engines"][0]
            installation.require_engine(self.engine)
            if self.engine!="auto" and not installation.is_ready(self.engine):
                raise ValueError("Selected reader is unavailable / 当前引擎不可用")
            if self.engine!=options.get("engine"):
                raise ValueError("Settings changed. Refresh first. / 引擎设置已变化，请刷新")
        self.token=secrets.token_hex(16)
        self.proc=None
        self.running=False
        self.last=time.monotonic()
        self.stopping=False
        self.writer=None

    def close(self):
        if self.writer is not None:
            self.writer.close()
            self.writer=None
        proc,self.proc=self.proc,None
        if proc is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            finally:
                proc.stdout.close()

    def _read(self,data):
        if self.proc is None:
            cmd=[sys.executable,"-I","-B","-X","utf8",str(HERE/"worker.py"),"single" if self.single else "batch",
                 str(self.data),self.engine,self.project]
            if self.small_text:
                cmd.append("--verify-ids" if self.small_text=="verify" else "--small-text")
            self.proc=subprocess.Popen(cmd,cwd=ROOT,env=child_env(self.data,low_resource=self.low_resource),
                                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        proc=self.proc
        timer=threading.Timer(240,proc.kill)
        timer.daemon=True
        timer.start()
        try:
            proc.stdin.write(f"{len(data)}\n".encode("ascii"))
            proc.stdin.write(data)
            proc.stdin.flush()
            line=proc.stdout.readline(2*TEXT_BYTES)
            if not line.endswith(b"\n"):
                raise RuntimeError("Reader stopped")
            return json.loads(line)
        except (RuntimeError,OSError,ValueError) as exc:
            self.close()
            raise ValueError("Reader stopped or timed out / 引擎中断或超时，可重试") from exc
        finally:
            timer.cancel()

    def finish_page(self, page, metadata, recovery):
        """Score after OCR. Acknowledge each saved page only after commit."""
        name=metadata["name"]
        answer=metadata.get("answer","")
        ref_error=metadata.get("refError","")
        if not (isinstance(name,str) and 0<len(name)<=2048 and isinstance(answer,str)
                and len(answer)<=12000 and isinstance(ref_error,str) and len(ref_error)<=12000):
            raise ValueError("Invalid batch metadata")
        saved=dict(page,name=name)
        result=dict(page=saved)
        if page["status"]=="ok":
            result["page"]=dict(saved,reference_error=ref_error,evaluation=score_page(saved,answer or None))
        stamp=metadata.get("checkpoint")
        if stamp is not None:
            if not isinstance(stamp,dict):
                raise ValueError("Invalid checkpoint")
            record=dict(position=stamp["position"],saved=saved,refError=ref_error,
                        answer=answer if page["status"]=="ok" else "")
            if self.writer is None:
                self.writer=recovery.writer()
            result["checkpoint"]=recovery.update(dict(stamp,items=[record]),writer=self.writer)
        return result

    def process(self, data, extension):
        start=time.perf_counter()
        decision=None
        if self.kind=="images":
            if not 0<len(data)<=IMAGE_BYTES:
                raise ValueError("Invalid image size / 图片大小不符合要求")
            page=self._read(data)
            if "error" in page:
                if self.engine=="umi":
                    from adaptive_ocr.external import UmiCheckTimeout, UmiReadTimeout
                    for error in (UmiCheckTimeout,UmiReadTimeout):
                        if page["error"]==error.__name__:
                            raise ValueError(error.message)
                raise ValueError("Cannot read image / 无法读取图片 · "+page["error"])
            raw,reading=page["raw"],page["text"]
            warnings=list(page["warnings"])
            check=page["review"]
            engines=page["used"]
            decision=page.get("processing")
        else:
            if extension not in TEXT or not 0<len(data)<=TEXT_BYTES:
                raise ValueError("Expected TXT, JSON or TSV up to 2 MiB / 文字文件限 2 MiB")
            doc=parse_ocr_output(data,format=TEXT[extension])
            raw,reading=doc.raw,doc.text
            if not reading.strip():
                raise ValueError("Empty text / 原文为空")
            warnings=list(doc.warnings)
            check=doc.review_required
            engines=[]
        elapsed=(time.perf_counter()-start)*1000
        if max(len(raw),len(reading))>12000 or "\0" in raw+reading:
            raise ValueError("Use at most 12000 characters per page / 每页最多 12000 个字符")
        preview=reading
        review_ms=0
        if reading.strip():
            try:
                result=review(self.data/"learning.sqlite3",self.project,reading,self.closed_catalog)
            except sqlite3.Error as exc:
                raise ValueError("Project unavailable / 无法读取项目词库") from exc
            preview=result["preview"]
            review_ms=result["review_ms"]
            check=check or any(w["source"] for w in result["words"])
        elif "empty-reading" not in warnings:
            warnings.append("empty-reading")
        row=dict(status="ok",raw=raw,reading=reading,preview=preview,final=preview,
                    review_required=bool(check or warnings or raw!=preview),confirmed=False,
                    engines=engines,project=display_name(self.project),warnings=warnings,processing=decision,
                    timings_ms={"ocr" if self.engine else "import":elapsed,"review":review_ms})
        if self.kind=="images" and page.get("review_evidence") is not None:
            row["review_evidence"]=page["review_evidence"]
        return row
