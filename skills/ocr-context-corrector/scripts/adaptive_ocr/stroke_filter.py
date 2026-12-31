"""Local stroke reconstruction for small text.

The filters predict grayscale patches, never characters.
It uses synthetic training data and has no mutable or per-user state.
"""
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=10)
def _layers(profile):
    import numpy as np

    filenames = {"screen": "stroke_filter.npz", "desktop": "desktop_strokes.npz",
                 "mono": "mono_strokes.npz", "faint": "faint_strokes.npz",
                 "review": "review_strokes.npz", "panel": "panel_strokes.npz",
                 "jpeg_detail": "jpeg_detail.npz", "jpeg": "jpeg_strokes.npz", "ui": "ui_strokes.npz",
                 "bitmap": "bitmap_strokes.npz"}
    with np.load(Path(__file__).with_name(filenames[profile]), allow_pickle=False) as data:
        layers = []
        for i in range(8 if profile == "jpeg_detail" else 5):
            bias = data[f"b{i}"]
            kernel = data[f"w{i}"].transpose(0, 2, 3, 1)
            layers.append((kernel.reshape(len(bias), -1).T.copy(), bias))
        return layers


def restore(blue, green, red, *, profile="screen"):
    """Return a 2x uint8 crop, or a 4x float ink map for alternate views."""
    import numpy as np
    from numpy.lib.stride_tricks import sliding_window_view

    height, width = green.shape
    # Ink level and two signed differences retain edge offsets.
    x = np.stack((255-green, 2*(green-red), 2*(green-blue)), axis=2) / 255
    layers = _layers(profile)
    for i, (weights, bias) in enumerate(layers):
        padded = np.pad(x, ((1, 1), (1, 1), (0, 0)))
        windows = sliding_window_view(padded, (3, 3), axis=(0, 1))
        windows = windows.transpose(0, 1, 3, 4, 2)
        # Bound the temporary matrix to 8,192 neighbourhoods per tile.
        rows = max(1, 8192 // width)
        x = np.empty((height, width, len(bias)), dtype=np.float32)
        for top in range(0, height, rows):
            block = windows[top:top+rows].reshape(-1, weights.shape[0])
            target = x[top:top+rows]
            np.matmul(block, weights, out=target.reshape(-1, len(bias)))
        x += bias
        if i + 1 < len(layers):
            np.maximum(x, 0, out=x)
    if profile == "review":
        return x.reshape(height, width, 4, 4).transpose(0, 2, 1, 3).reshape(height*4, width*4)
    ink = x.reshape(height, width, 2, 2).transpose(0, 2, 1, 3)
    return np.clip(255-255*ink.reshape(height*2, width*2), 0, 255).astype(np.uint8)
