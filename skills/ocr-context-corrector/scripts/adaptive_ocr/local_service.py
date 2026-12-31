"""Opt-in adapter for a trusted, existing OCR service on this computer."""
from http.client import HTTPConnection, HTTPException
import base64
import json
from math import isfinite
import re

from .ocr_export import parse_ocr_output

_MAX_OUTPUT = 2*1024*1024


class LocalOCRService:
    """POST a PNG to one explicit IPv4 loopback endpoint. No retries or redirects."""

    def __init__(self, port, *, path="/ocr", request_format="png", response_format="json",
                 text_path=None, timeout=30):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Supply an explicit local port between 1 and 65535")
        if (not isinstance(path,str) or not re.fullmatch(r"/[A-Za-z0-9._~/-]{0,255}", path)
                or "//" in path or any(part in (".","..") for part in path.split("/"))):
            raise ValueError("Use a local API path such as /ocr")
        if request_format not in ("png","base64") or response_format not in ("json","text","tsv"):
            raise ValueError("Unsupported local OCR format")
        if text_path is not None and (response_format!="json" or not isinstance(text_path,str)
                                      or not text_path or len(text_path)>512):
            raise ValueError("A text path requires a JSON response")
        if type(timeout) not in (int,float) or not isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError("Use a timeout of up to 120 seconds")
        self.port = port
        self.path = path
        self.request_format = request_format
        self.response_format = response_format
        self.text_path = text_path
        self.timeout = timeout

    def __call__(self, image):
        if isinstance(image, bytes):
            png = image
        else:
            from .pipeline import preprocess_image
            png = preprocess_image(image, mode="direct").png()
        if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png) > 64*1024*1024:
            raise ValueError("Expected PNG bytes up to 64 MiB")
        body, content = png, "image/png"
        if self.request_format == "base64":
            body = json.dumps({"image":base64.b64encode(png).decode("ascii")}).encode("utf8")
            content = "application/json"
        connection = HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            connection.request("POST", self.path, body=body, headers={"Content-Type":content})
            response = connection.getresponse()
            if not 200 <= response.status < 300:
                raise RuntimeError(f"Local OCR returned HTTP {response.status}")
            payload = response.read(_MAX_OUTPUT+1)
            if len(payload)>_MAX_OUTPUT:
                raise ValueError("Local OCR response exceeds 2 MiB")
        except (HTTPException,OSError) as exc:
            raise RuntimeError("Cannot read from the configured local OCR service") from exc
        finally:
            connection.close()
        return parse_ocr_output(payload, format=self.response_format, text_path=self.text_path)
