"""Caller-owned local OCR engines. No adapters or model paths are loaded from a document."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import re
from typing import Optional


@dataclass(frozen=True)
class EngineText:
    text: str
    confidence: Optional[float] = None

    def __post_init__(self):
        if not isinstance(self.text, str):
            raise ValueError("OCR output must be a string")
        if self.confidence is not None and (type(self.confidence) not in (int, float)
                                            or not 0 <= self.confidence <= 1):
            raise ValueError("Expected an optional score in [0, 1]")


def as_reading(value):
    return value if isinstance(value, EngineText) else EngineText(value)


def check_names(engines, primary):
    if (not isinstance(engines, dict) or not 1 <= len(engines) <= 8
            or any(not isinstance(k, str) or not k.strip() for k in engines)
            or primary not in engines):
        raise ValueError("Supply one to eight named engines including the primary")


def escalation_reason(reading):
    """Routing hints only. Never assign a line score to a particular character."""
    if not reading.text.strip():
        return "empty"
    if reading.confidence is not None and reading.confidence < .95:
        return "weak-reading"
    if "\ufffd" in reading.text:
        return "damaged-text"
    if re.search(r"[a-z]{2}[A-Z][a-z]{2}", reading.text):
        return "possible-missing-space"
    if reading.confidence is None:
        return "no-score"
    return None


def collect(image, engines, *, primary, strategy="selective"):
    """Run callbacks on one image. Independent engines must use independent instances."""
    check_names(engines, primary)
    if strategy not in ("single", "serial", "parallel", "selective"):
        raise ValueError("Unknown OCR strategy")
    if not all(callable(f) for f in engines.values()):
        raise ValueError("Expected one callable per engine")
    names = [primary] + sorted(k for k in engines if k != primary)
    failures = {}
    results = {}

    def receive(key, task):
        try:
            results[key] = as_reading(task())
        except Exception as exc:
            if key == primary:
                raise
            failures[key] = type(exc).__name__

    if strategy == "parallel":
        with ThreadPoolExecutor(max_workers=len(names)) as pool:
            jobs = {name: pool.submit(engines[name], image) for name in names}
            for name in names:
                receive(name, jobs[name].result)
        reason = "always"
    else:
        receive(primary, lambda: engines[primary](image))
        reason = "always" if strategy == "serial" else escalation_reason(results[primary])
        if strategy == "single":
            reason = None
        if reason:
            for name in names[1:]:
                receive(name, lambda: engines[name](image))
    return results, failures, reason
