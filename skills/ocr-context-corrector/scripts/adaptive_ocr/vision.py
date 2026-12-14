"""Single-region OCR via an explicitly selected, local llama.cpp vision server."""
import base64
from dataclasses import dataclass, replace
from http.client import HTTPConnection, HTTPException
import json
import math
import re

from .image import ImageResult, _LIMIT, _prepare, _warnings


PROMPTS = {
    "glm-ocr": "Text Recognition:",
    "qwen3-vl": ("Transcribe all visible English text exactly as printed. Keep original "
                 "spelling, case, numbers and punctuation. Only output the text, no commentary or Markdown."),
    "paddleocr-vl": "OCR:",
}
_MAX_RESPONSE = 1024 * 1024


@dataclass(frozen=True)
class VisionResult(ImageResult):
    """A region-level reading without fabricated confidence or geometry."""
    engine: str = ""
    finish_reason: str = ""
    findings: tuple = ()


def _choose(plan, engine):
    if plan.requested != "auto":
        return plan
    w, h = plan.source_size
    if engine == "paddleocr-vl":
        reason = "vision-original"
    elif (w*2+64)*(h*2+64) <= _LIMIT:
        return replace(plan, selected="enlarge_review", scale=2, padding=32,
                       reason="vision-2x")
    else:
        reason = "vision-size-limit"
    return replace(plan, selected="review", scale=1, padding=0, reason=reason)


def _decode(payload):
    try:
        body = json.loads(payload)
        choice, = body["choices"]
        text = choice["message"]["content"]
        status = choice["finish_reason"]
        if not isinstance(text, str) or not isinstance(status, str):
            raise ValueError
    except (KeyError, IndexError, TypeError, ValueError):
        raise ValueError("Invalid response from local OCR server") from None
    return text, status


class LocalVision:
    """One trusted server per model. No remote URL, redirects, or proxy discovery."""

    def __init__(self, engine, port, api_key=None, timeout=120, max_tokens=384):
        if engine not in PROMPTS:
            raise ValueError("Unknown vision model")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Use a local port from 1 to 65535")
        if type(max_tokens) is not int or not 1 <= max_tokens <= 8192:
            raise ValueError("Use a token budget from 1 to 8192")
        if type(timeout) not in (float, int) or not math.isfinite(timeout) or not 0 < timeout <= 600:
            raise ValueError("Use a timeout in (0, 600] seconds")
        if api_key is not None and (not isinstance(api_key, str)
                                   or not re.fullmatch(r"[!-~]+", api_key)):
            raise ValueError("Invalid local OCR key")
        self.engine = engine
        self.port = port
        self._key = api_key
        self.timeout = timeout
        self.max_tokens = max_tokens

    def _generate(self, frame):
        import cv2
        ok, image = cv2.imencode(".png", frame)
        if not ok:
            raise ValueError("Could not encode input image")
        data = base64.b64encode(image).decode("ascii")
        message = [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + data}},
                   {"type": "text", "text": PROMPTS[self.engine]}]
        request = dict(model=self.engine, messages=[dict(role="user", content=message)],
                       max_tokens=self.max_tokens, temperature=0, seed=42,
                       stream=False, cache_prompt=False)
        headers = {"Content-Type": "application/json"}
        if self._key is not None:
            headers["Authorization"] = "Bearer " + self._key
        conn = HTTPConnection("127.0.0.1", port=self.port, timeout=self.timeout)
        try:
            conn.request("POST", "/v1/chat/completions", json.dumps(request).encode(), headers)
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"Local OCR server returned HTTP {response.status}")
            payload = response.read(_MAX_RESPONSE + 1)
            if len(payload) > _MAX_RESPONSE:
                raise ValueError("Local OCR response is too large")
        except (OSError, HTTPException) as exc:
            raise RuntimeError("Check the local llama-server process, port and timeout") from exc
        finally:
            conn.close()
        return _decode(payload)

    def read_region(self, frame, plan):
        from .english import review_english
        plan = _choose(plan, self.engine)
        raw, finish = self._generate(_prepare(frame, plan))
        warnings = []
        if finish != "stop":
            warnings.append("output-truncated" if finish == "length" else "unexpected-stop")
        if not raw.strip():
            warnings.append("empty-output")
        if re.search(r"(.{8,64})\1{3,}", raw, re.DOTALL):
            warnings.append("repeated-output")
        text, findings = raw, ()
        if not warnings and plan.selected.endswith("review"):
            result = review_english(raw)
            text, findings = result.text, result.findings
        warnings.extend(_warnings(raw))
        return VisionResult(raw, text, plan, (), None,
                            bool(warnings or findings or text != raw), tuple(warnings),
                            self.engine, finish, findings)
