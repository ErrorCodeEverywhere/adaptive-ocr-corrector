"""Local, reusable line readers for the image pipeline. One request at a time."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading

from .layout import OCRLine


class _Worker:
    def __init__(self, command, backend=None):
        self.backend = backend
        self.command = command
        self.process = None
        self.lock = threading.Lock()

    def _stop(self):
        proc, self.process = self.process, None
        if proc is None:
            return
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        finally:
            proc.stdout.close()

    def close(self):
        with self.lock:
            self._stop()

    def read_lines(self, frame):
        import cv2
        ok, png = cv2.imencode(".png", frame)
        if not ok:
            raise ValueError("Could not encode input image")
        with self.lock:
            if self.process is None:
                self.process = subprocess.Popen(
                    self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            proc = self.process
            # Bound startup, write and response time, even if the helper stops reading.
            watchdog = threading.Timer(120, proc.kill)
            watchdog.daemon = True
            watchdog.start()
            try:
                proc.stdin.write(base64.b64encode(png) + b"\n")
                proc.stdin.flush()
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError("Local OCR worker exited. Check engine and English language data.")
                rows = json.loads(line.decode("utf-8-sig"))
                if not isinstance(rows, list):
                    raise ValueError("Expected an array of OCR lines")
                return tuple(OCRLine(**row) for row in rows)
            except BaseException:
                self._stop()
                raise
            finally:
                watchdog.cancel()


def tesseract_js(module_dir, language_file):
    """Use a trusted local Tesseract.js installation and compressed English LSTM data."""
    module = Path(module_dir).resolve()
    lang = Path(language_file).resolve()
    if not (module / "package.json").is_file() or lang.name != "eng.traineddata.gz" or not lang.is_file():
        raise ValueError("Provide a local tesseract.js package directory and eng.traineddata.gz")
    node = shutil.which("node")
    if not node:
        raise OSError("Tesseract.js requires Node.js")
    return _Worker([node, str(Path(__file__).with_name("tesseract.cjs")), str(module), str(lang)], "tesseract-js")


def windows_ocr():
    """Use the built-in Windows Media OCR engine and installed en-US language data."""
    if os.name != "nt":
        raise OSError("Windows OCR requires Windows")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = Path(__file__).with_name("windows.ps1").read_text(encoding="utf8")
    return _Worker([str(shell), "-NoProfile", "-NonInteractive", "-Command", script], "windows")
