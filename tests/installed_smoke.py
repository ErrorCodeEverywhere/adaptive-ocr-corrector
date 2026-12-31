"""Run against the installed wheel without adding the checkout to sys.path."""
from pathlib import Path
import importlib.metadata
import re
import subprocess
import json
import sys

before = list(sys.path)
from adaptive_ocr import Corrector, Pipeline, __version__

import adaptive_ocr
for filename in ("tesseract.cjs", "windows.ps1", "stroke_filter.npz", "desktop_strokes.npz", "mono_strokes.npz", "faint_strokes.npz", "review_strokes.npz", "panel_strokes.npz", "jpeg_strokes.npz", "jpeg_detail.npz", "ui_strokes.npz", "bitmap_strokes.npz", "font_checks.npz", "panel_profiles.npz", "DejaVu-LICENSE.txt", "THIRD-PARTY.md", "CMU-LICENSE.txt", "cmudict-package-LICENSE.txt", "jieba-LICENSE.txt", "han-terms.txt", "han-shapes.txt", "english.txt"):
    assert Path(adaptive_ocr.__file__).with_name(filename).is_file()
assert sys.path == before
assert __version__ == importlib.metadata.version("adaptive-ocr-corrector")
assert Pipeline().correct_text("The optional arqument is missing.").text == "The optional argument is missing."
assert Pipeline().correct_result({"rec_texts":["Existing OCR","export"]}).text == "Existing OCR\nexport"
with Corrector("test") as model:
    assert model.correct("HOM", context="火腿").text == "HAM"
    assert model.correct("FUN", context="乐趣").text == "FUN"

root = Path(__file__).resolve().parents[1]
for name in ["README.md", "README.zh-CN.md"]:
    snippets = re.findall(r"`{3}python\n(.*?)`{3}", (root / name).read_text("utf8"), re.S)
    assert snippets, name
    for snippet in snippets:
        exec(compile(snippet, name, "exec"), {})
check = json.loads(subprocess.check_output([sys.executable, "-I", "-B", "-m", "adaptive_ocr", "--self-test"]))
assert check["ok"] and check["version"] == __version__
print("Installed package and README examples passed.")
