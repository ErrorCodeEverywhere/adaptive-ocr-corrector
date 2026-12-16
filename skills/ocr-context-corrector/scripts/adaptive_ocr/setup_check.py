"""Offline configuration checks. Never start a model, open a URL or load a key."""
import os
import shutil
from importlib.util import find_spec
from pathlib import Path

from .vision_server import WEIGHTS, SERVER_NAMES


def local_paths(folder):
    """Use a single explicitly trusted directory, never the image's location."""
    root = Path(folder).expanduser().resolve()
    name = "llama-server.exe" if os.name == "nt" else "llama-server"
    server = root / "bin" / name
    if os.name == "nt" and not server.exists():
        single = root / "bin" / "llama.exe"
        if single.is_file():
            server = single
    return server, root / "models"


def _file_status(path):
    if not path.is_file():
        return "missing"
    try:
        with path.open("rb") as stream:
            return "present" if stream.read(4) == b"GGUF" else "invalid header"
    except OSError:
        return "unreadable"


def setup_report(*, server=None, model_dir=None, profiles=None):
    """Report availability only. A successful check is not an inference test."""
    from . import __version__
    missing = [name for name in ("numpy", "PIL", "cv2") if find_spec(name) is None]
    lines = [f"Adaptive OCR Corrector {__version__} | offline setup check"]
    lines.append("Image dependencies: " + ("missing " + ", ".join(missing) if missing
                                          else "packages found"))
    if missing:
        lines.append("Install from the source folder: python -m pip install \".[image]\"")
    lines.append("Windows OCR: " + ("check en-US OCR language pack" if os.name == "nt"
                                   else "requires Windows"))
    lines.append("Tesseract.js: " + ("Node.js found" if shutil.which("node") else "Node.js missing")
                 + " (module and language file checked at runtime)")
    paddle = all(find_spec(k) is not None for k in ("paddle", "paddleocr"))
    lines.append("PP-OCRv5: " + ("Python packages found" if paddle else "optional packages missing"))
    if not (server or model_dir):
        lines.append("Local vision: use --local-dir PATH to check bin/ and models/.")
        return lines, not missing and not profiles
    server_ok = bool(server and Path(server).is_file() and os.access(server, os.X_OK)
                     and Path(server).name.lower() in SERVER_NAMES)
    lines.append("Local runtime: " + (Path(server).name + " found" if server_ok
                                     else "missing or not executable"))
    found = []
    for name in profiles or WEIGHTS:
        issues = []
        for filename in WEIGHTS[name]:
            state = _file_status(Path(model_dir)/filename) if model_dir else "missing"
            if state != "present":
                issues.append(f"{filename} ({state})")
        if not issues:
            found.append(name)
        lines.append(name + ": " + (", ".join(issues) if issues else "both GGUF headers found"))
    ok = server_ok and bool(found) and not missing and (not profiles or set(found)==set(profiles))
    if ok:
        lines.append("Files found. Use --engine " + found[0] + " to try one model.")
    lines.append("Checks headers only. Verify trusted binaries and model hashes before use.")
    return lines, ok
