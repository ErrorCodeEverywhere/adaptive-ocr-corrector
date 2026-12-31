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

    def _start(self):
        if self.process is None:
            self.process = subprocess.Popen(
                self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return self.process

    def start_windows(self):
        """Overlap WinRT startup with decoding a submitted image. Send no pixels."""
        if self.backend != "windows":
            raise ValueError("Only the Windows OCR worker supports early startup")
        with self.lock:
            self._start()

    def read_lines(self, frame):
        return tuple(OCRLine(**row) for row in self._request(frame))

    def paddle_line(self, frame):
        if self.backend != "paddle":
            raise ValueError("Paddle line recognition requires the selected Paddle worker")
        rows = self._request(frame, prefix=b"line:")
        if len(rows) != 1:
            raise ValueError("Expected one Paddle line")
        return rows[0]

    def windows_details(self, frame):
        """Read lines and their word rectangles in the same Windows OCR pass."""
        if self.backend != "windows":
            raise ValueError("Word rectangles require Windows OCR")
        return self._details(frame,self._request(frame, prefix=b"words:"))

    @staticmethod
    def _details(frame, rows):
        lines, words = [], []
        height, width = frame.shape[:2]
        for row in rows:
            for text, *box in row.pop("words"):
                words.append(OCRLine(text, tuple(box)))
            lines.append(OCRLine(**row))
        if any(line.box[2] > width or line.box[3] > height for line in lines + words):
            raise ValueError("Windows OCR returned an out-of-bounds box")
        return tuple(lines), tuple(words)

    def windows_views(self, frames):
        """Send the five monochrome views together, preserving order and pixels."""
        import cv2
        if self.backend != "windows" or len(frames)!=5:
            raise ValueError("Expected five Windows OCR views")
        encoded=[]
        for frame in frames:
            ok, png = cv2.imencode(".png",frame)
            if not ok:
                raise ValueError("Could not encode OCR view")
            encoded.append(base64.b64encode(png))
        rows=self._exchange(b"views:"+b",".join(encoded))
        if len(rows)!=len(frames):
            raise ValueError("Incomplete Windows OCR response")
        return [self._details(frame,group) for frame,group in zip(frames,rows)]

    def _request(self, frame, prefix=b""):
        import cv2
        ok, png = cv2.imencode(".png", frame)
        if not ok:
            raise ValueError("Could not encode input image")
        return self._exchange(prefix + base64.b64encode(png))

    def _exchange(self, body):
        with self.lock:
            proc = self._start()
            # Bound startup, write and response time, even if the helper stops reading.
            watchdog = threading.Timer(120, proc.kill)
            watchdog.daemon = True
            watchdog.start()
            try:
                proc.stdin.write(body + b"\n")
                proc.stdin.flush()
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError("Local OCR worker exited. Check engine and English language data.")
                rows = json.loads(line.decode("utf-8-sig"))
                if not isinstance(rows, list):
                    raise ValueError("Expected an array of OCR lines")
                return rows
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
