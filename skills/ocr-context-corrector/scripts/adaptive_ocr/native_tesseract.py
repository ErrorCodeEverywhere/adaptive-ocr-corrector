"""Read a PNG through an existing Tesseract CLI without changing its installation."""
from pathlib import Path
import subprocess

from .layout import OCRLine


def parse_tsv(text):
    """Preserve Tesseract's reading order, grouping word rows into lines."""
    rows = text.lstrip("\ufeff").splitlines()
    header = "level page_num block_num par_num line_num word_num left top width height conf text"
    if not rows or rows[0].split() != header.split():
        raise ValueError("Tesseract did not return TSV output")
    lines = {}
    for row in rows[1:]:
        fields = row.split("\t", 11)
        if fields[0] != "5":
            continue
        if len(fields) != 12:
            raise ValueError("Incomplete Tesseract TSV word")
        word = fields[11].strip()
        if not word:
            continue
        x, y, width, height = map(int, fields[6:10])
        score = float(fields[10])
        if min(x, y) < 0 or min(width, height) <= 0 or not -1 <= score <= 100:
            raise ValueError("Invalid Tesseract word metadata")
        key = tuple(fields[1:5])
        lines.setdefault(key, []).append((word, x, y, x+width, y+height, score))
    result = []
    for words in lines.values():
        labels, left, top, right, bottom, scores = zip(*words)
        confidence = min(scores)
        result.append(OCRLine(" ".join(labels), (min(left),min(top),max(right),max(bottom)),
                              confidence / 100 if confidence >= 0 else None))
    return tuple(result)


class NativeTesseract:
    backend = "tesseract"

    def __init__(self, executable, *, language=None):
        import re
        path = Path(executable) if executable else None
        if path is None or not path.is_absolute() or not path.is_file():
            raise ValueError("Select an installed Tesseract executable by absolute path")
        if language is not None and (not isinstance(language, str) or not re.fullmatch(
                r"[a-zA-Z0-9_]+(?:\+[a-zA-Z0-9_]+)*", language)):
            raise ValueError("Invalid Tesseract language")
        self.path = path
        self.language = language

    def read_lines(self, frame):
        import cv2
        ok, png = cv2.imencode(".png", frame)
        if not ok:
            raise ValueError("Cannot encode PNG")
        command = [str(self.path), "stdin", "stdout"]
        if self.language:
            command.extend(["-l", self.language])
        command.extend(["-c", "tessedit_create_tsv=1"])
        try:
            result = subprocess.run(command, input=png.tobytes(), capture_output=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                    cwd=self.path.parent, timeout=90)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Local Tesseract timed out") from exc
        if result.returncode:
            raise RuntimeError("Local Tesseract failed. Check its language data and TESSDATA_PREFIX.")
        return parse_tsv(result.stdout.decode("utf-8-sig"))
