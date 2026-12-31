"""Pool isolated synthetic characters for the b18 preview check.

The input is a fresh directory from paddle_b18_glyphs.cjs. No OCR readings,
field names, evaluation screenshots or full words are used in this step.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def build(root, output):
    meta = json.loads((root / "metrics.json").read_text("utf8"))
    chars = meta["chars"]
    styles = meta["styles"]
    if len(styles) != 216 or len(set(chars)) != len(chars):
        raise ValueError("Unexpected rendering grid")
    features, widths = [], []
    for i, style in enumerate(styles):
        path = root / f"{i}.png"
        frame = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if frame is None or frame.shape[:2] != (16*((len(chars)*8+31)//32), 512):
            raise ValueError(f"Wrong dimensions in {path.name}")
        if style["dark"] != (i >= len(styles)//2):
            raise ValueError("Expected light backgrounds followed by dark backgrounds")
        ink = np.abs(frame.astype(np.float32)-frame[0, 0]).mean(axis=2)
        grid = ink / (198 if style["dark"] else 210)
        tiles = grid.reshape(-1, 16, 32, 16).transpose(0, 2, 1, 3).reshape(-1, 16, 16)
        tiles = tiles[:len(chars)*8].reshape(len(chars), 8, 16, 16)
        # Measure all characters from the same cap height. Vertical moments
        # retain the difference between a low dot and a central dash.
        cap = tiles[chars.index("H")]
        top = np.flatnonzero(cap.max(axis=(0, 2)) > .25)[0]
        y = (np.arange(16)-top-2.5)/2
        weights = np.array([np.ones(16), y, y*y], dtype=np.float32)
        features.append(np.einsum("cy,ijyx->ijxc", weights, tiles))
        widths.append(style["advance"])
    widths = np.asarray(widths, dtype=np.float32)
    if widths.shape != (len(styles), len(chars)) or not np.all((widths > 0) & (widths < 16)):
        raise ValueError("Invalid character advances")
    with output.open("xb") as stream:
        np.savez_compressed(stream, chars=chars, widths=widths,
                            features=np.round(np.array(features)*64).astype(np.int16))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.directory, args.output)
