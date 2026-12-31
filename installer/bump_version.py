"""Increment the preview number once per feature update, then refresh the historical chart archive."""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/ocr-context-corrector"


def bump():
    project = ROOT / "pyproject.toml"
    version = re.search(r'^version = "([^"]+)"', project.read_text("utf8"), re.M).group(1)
    match = re.fullmatch(r"(\d+\.\d+\.\d+(?:a|b|rc))(\d+)", version)
    if not match:
        raise ValueError("Choose the next release series before incrementing a stable version.")
    updated = match[1] + str(int(match[2]) + 1)
    paths = [project, SKILL/"SKILL.md", SKILL/"scripts/adaptive_ocr/__init__.py",
             *(ROOT/name for name in ("README.md","README.zh-CN.md","START-HERE.md","RELEASE.md","VERSIONING.md")),
             *(SKILL/"references"/name for name in ("release.md","start.md","vision.md"))]
    originals = {path:path.read_bytes() for path in paths}
    for path, data in originals.items():
        if version.encode() not in data:
            raise ValueError(f"Version mismatch in {path}")
    try:
        for path, data in originals.items():
            text = data.decode("utf8").replace(version, updated)
            path.write_bytes(text.encode("utf8"))
        subprocess.run([sys.executable,"-B",str(ROOT/"benchmarks/render.py")],check=True)
    except Exception:
        for path, data in originals.items():
            path.write_bytes(data)
        raise
    print(f"Adaptive OCR Corrector v{updated}")


if __name__ == "__main__":
    bump()
