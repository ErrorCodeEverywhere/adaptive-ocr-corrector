"""Adapters for initialized OCR engines. No discovery or dependency installation."""
import base64
from http.client import HTTPConnection, HTTPException
from socket import timeout as SocketTimeout
from time import monotonic
import json
import math

from .layout import OCRLine


def _python(value):
    return value.tolist() if callable(getattr(value, "tolist", None)) else value


def rapid_rows(result):
    """Normalize the current object and the legacy (lines, elapsed) result."""
    if hasattr(result, "txts"):
        texts = result.txts
        if texts is None:
            return []
        boxes, scores = result.boxes, result.scores
        if boxes is None or scores is None or len(texts)!=len(boxes) or len(texts)!=len(scores):
            raise ValueError("Inconsistent RapidOCR result lengths")
        return list(zip(boxes,texts,scores))
    if (isinstance(result,tuple) and len(result)==2 and
            (result[0] is None or isinstance(result[0],list))):
        return [] if result[0] is None else result[0]
    return result


def layout_lines(rows, width, height):
    """Use integer half-open bounds. Discard neither text nor confidence silently."""
    output=[]
    for row in rows:
        if isinstance(row,dict):
            box,text,score=row.get("box"),row.get("text"),row.get("score")
        else:
            box,text,score=row
        if not isinstance(text,str) or not text.strip():
            raise ValueError("Invalid OCR word")
        box=_python(box)
        if not isinstance(box,(tuple,list)):
            raise ValueError("Missing OCR rectangle")
        points=[_python(point) for point in box]
        if len(points)!=4 or not all(isinstance(p,(list,tuple)) and len(p)==2 for p in points):
            raise ValueError("Expected a four-corner OCR rectangle")
        xs,ys=zip(*(tuple(_python(c) for c in p) for p in points))
        if not all(isinstance(v,(float,int)) and math.isfinite(v) for v in xs+ys):
            raise ValueError("Non-finite OCR coordinates")
        bounds=(max(0,math.floor(min(xs))),max(0,math.floor(min(ys))),
                min(width,math.ceil(max(xs))),min(height,math.ceil(max(ys))))
        output.append(OCRLine(" ".join(text.splitlines()),bounds,
                              None if score is None else float(score)))
    return tuple(output)


class ExistingReader:
    """The caller retains ownership of the initialized Python reader."""
    def __init__(self, backend, reader):
        self.backend=backend
        self.reader=reader
        fn=reader if backend=="rapidocr" else getattr(reader,"readtext",None)
        if not callable(fn):
            raise TypeError("Supply an initialized reader")

    def read_lines(self, frame):
        if self.backend=="rapidocr":
            rows=rapid_rows(self.reader(frame))
        else:
            rows=self.reader.readtext(frame,detail=1,paragraph=False)
        return layout_lines(rows,frame.shape[1],frame.shape[0])


class UmiTimeout(RuntimeError):
    """A fixed Umi-OCR session should stop the page before sending more crops."""


class UmiCheckTimeout(UmiTimeout):
    message = ("Umi-OCR service check timed out before sending the image. Check the local port. "
               "/ Umi-OCR 服务检查超时，图片未发送。请核对本机端口。")


class UmiReadTimeout(UmiTimeout):
    message = ("Umi-OCR request timed out. Check the service before retrying. "
               "/ Umi-OCR 识别请求超时。请检查服务后再重试。")


class UmiReader:
    """Use an explicitly selected running Umi-OCR v2 service on IPv4 loopback."""
    backend="umi-ocr"

    def __init__(self, port=1224, *, timeout=30):
        if type(port) is not int or not 1<=port<=65535:
            raise ValueError("Invalid Umi-OCR port")
        if type(timeout) not in (int,float) or not 0<timeout<=120:
            raise ValueError("Invalid Umi-OCR timeout")
        self.port,self.timeout=port,timeout

    def _request(self, path, body=None, *, timeout=None):
        conn=HTTPConnection("127.0.0.1",self.port,timeout=self.timeout if timeout is None else timeout)
        try:
            conn.request("GET" if body is None else "POST",path,body=body,
                         headers={"Content-Type":"application/json"})
            response=conn.getresponse()
            if response.status!=200:
                raise RuntimeError(f"Umi-OCR HTTP {response.status}")
            raw=response.read(2*1024*1024+1)
            if len(raw)>2*1024*1024:
                raise ValueError("Umi-OCR response too large")
            obj=json.loads(raw)
        except (TimeoutError,SocketTimeout) as exc:
            error = UmiCheckTimeout if body is None else UmiReadTimeout
            raise error(error.message) from exc
        except (HTTPException,OSError,ValueError,RecursionError) as exc:
            raise RuntimeError("Check the local Umi-OCR HTTP service / 请检查本机 Umi-OCR 服务和端口") from exc
        finally:
            conn.close()
        if not isinstance(obj,dict):
            raise ValueError("Unexpected Umi-OCR response")
        return obj

    def check(self):
        # Only repeat the read-only preflight. A timed-out image POST could
        # already be running, and must never be replayed automatically.
        deadline=monotonic()+self.timeout
        try:
            options=self._request("/api/ocr/get_options",timeout=min(5,self.timeout/2))
        except UmiCheckTimeout:
            remaining=deadline-monotonic()
            if remaining<=0:
                raise
            options=self._request("/api/ocr/get_options",timeout=remaining)
        if not (isinstance(options.get("data.format"),dict) and
                any(isinstance(v,dict) for k,v in options.items() if k.startswith(("ocr.","tbpu.")))):
            raise ValueError("Not a compatible Umi-OCR service / 端口未返回兼容的 Umi-OCR 参数")
        return True

    def read_lines(self, frame):
        import cv2
        self.check()
        ok,encoded=cv2.imencode(".png",frame)
        if not ok:
            raise ValueError("Cannot encode OCR input")
        payload=json.dumps({"base64":base64.b64encode(encoded).decode("ascii"),
                            "options":{"data.format":"dict","tbpu.parser":"none"}}).encode("ascii")
        result=self._request("/api/ocr",payload)
        code=result.get("code")
        if code==101:
            return ()
        if code!=100 or not isinstance(result.get("data"),list):
            raise RuntimeError("Umi-OCR did not return word boxes / Umi-OCR 识别失败")
        return layout_lines(result["data"],frame.shape[1],frame.shape[0])
