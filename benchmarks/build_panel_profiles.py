"""Pool synthetic fragments from paddle_b17_profiles.cjs into column profiles."""
import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr.panel_profiles import profile


def build(directory, output):
    words = json.loads((directory / "parts.json").read_text(encoding="utf8"))
    files = [directory / f"{tone}-{family}-{size}.png"
             for family in range(6) for size in range(14, 18) for tone in ("light", "dark")]
    rows = set()
    for path in files:
        frame = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if frame is None or frame.shape[:2] != (16*((len(words)*8+63)//64), 64*32):
            raise ValueError(f"Invalid reference dimensions for {path.name}")
        grid = np.abs(frame.astype(np.float32)-frame[0, 0]).mean(axis=2) / 220
        tiles = grid.reshape(-1, 16, 64, 32).transpose(0, 2, 1, 3).reshape(-1, 16, 32)
        for i, patch in enumerate(tiles[:len(words)*8]):
            described = profile(patch / max(1e-4, patch.max()))
            if described:
                height, features = described
                rows.add(((i//8, height, len(features), int(path.name.startswith("dark"))),
                          features.tobytes()))
    ordered = sorted(rows)
    info = np.array([x for x, _ in ordered], dtype=np.uint16)
    data = np.frombuffer(b"".join(y for _, y in ordered), np.uint8)
    with output.open("xb") as stream:
        np.savez_compressed(stream, labels=np.array(words), info=info, data=data)
    print(f"{len(rows)} distinct column profiles")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    build(options.directory, options.output)
