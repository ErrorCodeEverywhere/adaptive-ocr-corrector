"""Opt-in, single-read preparation for small English screen text.

Only pixels enter this module. Never read a reference, an OCR result, the
source filename, or project history when selecting a view.
"""
import re

from .image import ImagePlan, _LIMIT


# Whole-line protection also covers a code split by OCR into several words.
# This cannot validate an OCR reading or restore a character already lost.
_CODE = re.compile(r"[0-9]|\b[A-Z][A-Z_-]{4,}\b")


def identifier_lines(text):
    """Half-open character offsets for immutable, potentially coded lines."""
    return tuple((m.start(), m.end()) for m in re.finditer(r"[^\r\n]+", text)
                 if _CODE.search(m.group()))


def _fits(w, h, scale):
    width, height = w * scale + 64, h * scale + 64
    # Narrow rows can span several columns without a large pixel buffer.
    max_side = 8192 if w >= 8 * h else 4096
    return max(width, height) <= max_side and width * height <= _LIMIT


def _quantized_blocks(gray, *, legacy=False):
    """Look for weak AC coefficients in aligned blocks with visible strokes.

    A cue for JPEG-like loss, not a file-format or quality detector. Ignore
    blank blocks, which would trivially pass the sparsity test.
    """
    import cv2
    import numpy as np

    h, w = (size // 8 for size in gray.shape)
    if not h or not w:
        return False
    tiles = gray[:8*h, :8*w].reshape(h, 8, w, 8).transpose(0, 2, 1, 3)
    tiles = tiles.reshape(-1, 8, 8).astype(np.float32)
    active = tiles[tiles.std(axis=(1, 2)) > 15]
    if len(active) < 3:
        return False
    ac = np.abs(np.stack([cv2.dct(tile).ravel()[1:] for tile in active]))
    # Smooth glyphs can also have weak coefficients. Check for loss of
    # mid-amplitude AC terms before choosing compression recovery.
    if legacy:
        return np.mean(ac < 2) >= .13
    return (np.mean(ac < 2) >= .125 and
            np.mean((ac >= 9) & (ac < 15)) < .115)


def _stroke_view(frame, gray, ink, height, *, legacy=False):
    """Use colour edges only where horizontal subpixel information survives."""
    import cv2
    import numpy as np
    from .stroke_filter import restore

    blue, green, red = cv2.split(frame.astype(np.float32))
    # A constant tint is not subpixel information. Chroma subsampling often
    # removes the alternating red/blue edges even on a colourful background.
    edges = np.abs(np.diff(blue - red, axis=1))[ink[:, 1:]]
    edge = float(edges.mean()) if edges.size else 0.
    sx = sy = 4
    shaded = np.count_nonzero(np.bincount(gray.ravel())) >= 32
    if edge >= 16:
        from .adaptive import _channel_order
        spread = np.ptp(frame, axis=2)
        order = _channel_order(blue, green, red, spread)
        if order is not None:
            red, blue = order
        # Keep the old view for strong edges, larger glyphs and clean
        # sparse pages. A mild horizontal stretch separates thin stems.
        mean = gray[ink].mean()
        # Isolated speckles and pale labels can have tiny fragmented
        # components. Don't stretch these as if they were complete glyphs.
        if (shaded and (legacy or height >= 4) and height <= 6 and edge < 55 and mean >= 130
                and (mean >= 144 or (gray == 255).mean() < .65)):
            dx, dy = (5, 4) if np.median(green) < 250 else (6, 5)
            h, w = gray.shape
            if _fits(w, h, dx):
                try:
                    pixels = restore(blue, green, red, profile="ui")
                except FileNotFoundError:
                    pass
                else:
                    return cv2.cvtColor(pixels, cv2.COLOR_GRAY2BGR), "small-text-ui", dx, dy
        pixels = restore(blue, green, red, profile="desktop")
        reason = "small-text-colour"
    else:
        # Colour subsampling can erase the edge signal. Never treat a
        # simple two-colour bitmap as a photographic compression artefact.
        if shaded and height <= (6 if legacy else 7):
            compressed = _quantized_blocks(gray, legacy=legacy)
            # Neutral grey panels are not necessarily tinted bitmaps.
            background = np.median(frame, axis=(0, 1))
            neutral = np.median(gray)
            flat_panel = np.mean(gray == neutral) >= .8
            if compressed or (height <= 6 and neutral < 250
                              and (legacy or np.ptp(background) >= 8 or flat_panel)):
                try:
                    if compressed:
                        y = gray.astype(np.float32)
                        if not legacy:
                            try:
                                pixels = restore(y, y, y, profile="jpeg_detail")
                            except FileNotFoundError:
                                legacy = True
                        if legacy:
                            restored = restore(y, y, y, profile="jpeg")
                            pixels = np.clip(255 - (255-restored.astype(np.float32))*1.2,
                                             0, 255).astype(np.uint8)
                        # Dense text often retains grey halos between adjacent
                        # strokes. Reinforce the dark centres, not the halos.
                        if not legacy and ink.mean() > .18:
                            density = (255 - pixels.astype(np.float32)) / 255
                            pixels = np.clip(255 - 255 * density**1.35 * 1.3,
                                             0, 255).astype(np.uint8)
                        reason = "small-text-jpeg"
                    else:
                        # Map a tinted paper background to neutral white.
                        base = np.percentile(frame, 60, axis=(0, 1)).astype(np.float32)
                        flat = np.clip(255 - (base-frame)*255/np.maximum(base, 180), 0, 255)
                        y = cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY)
                        pixels = restore(y, y, y, profile="bitmap")
                        reason = "small-text-bitmap"
                except FileNotFoundError:
                    pass
                else:
                    return cv2.cvtColor(pixels, cv2.COLOR_GRAY2BGR), reason, sx, sy
        # Reduce ringing around faint stems before restoring luminance.
        soft = 255 - (255 - gray.astype(np.float32)) * .85
        pixels = restore(soft, soft, soft, profile="faint")
        reason = "small-text-luma"
    return cv2.cvtColor(pixels, cv2.COLOR_GRAY2BGR), reason, sx, sy


def prepare(frame, *, legacy=False):
    """Estimate glyph height from ink components, including merged line bands."""
    import cv2
    import numpy as np

    h, w = frame.shape[:2]
    # A tightly cropped strip may have no background rows above/below
    # the glyphs. Avoid estimating the new noise profile on such crops.
    legacy = legacy or h < 12
    height = None

    def direct(reason):
        return frame.copy(), ImagePlan("small-text", "direct", reason, height, 1, 0, (w, h))

    if not _fits(w, h, 2):
        return direct("small-text-size-limit")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Bound component labelling even on large noisy screenshots. For a
    # larger page keep the original polarity and use a modest magnification.
    scale, reason, pixels = 3, "small-text-page", frame
    horizontal = None
    if gray.size <= 262144:
        ink = gray < 177
        if np.ptp(gray) < 16:
            return direct("small-text-low-contrast")
        # A fixed dark-ink cutoff can miss an entire low-contrast label
        # (e.g. light grey on white or grey text on a dark toolbar).
        low_contrast = not ink.any() or ink.all()
        if low_contrast:
            cutoff, _ = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
            ink = gray <= cutoff
        light = ink.mean() < .5
        mask = ink if light else gray > 177
        _, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
        glyphs = stats[1:]
        # Exclude rules spanning a whole table or clipped strip.
        heights = glyphs[(glyphs[:, cv2.CC_STAT_AREA] >= 3) &
                         (glyphs[:, cv2.CC_STAT_HEIGHT] < h * .8) &
                         (glyphs[:, cv2.CC_STAT_WIDTH] < w * .8), cv2.CC_STAT_HEIGHT]
        if len(heights) >= 3:
            height = float(np.percentile(heights, 90))
            if height > 30:
                return direct("small-text-large-glyphs")
            scale, reason = 6, "small-text-cubic"
            if gray.size >= 100000 and w < 8 * h and height >= 9:
                scale, reason = 3, "small-text-page"
            if height > 20:
                scale, reason = 2, "small-text-large-glyphs"
            if height < 8:
                scale, reason = 4, "small-text-sharp"
                if (light and 64 <= ink.sum() < .35 * gray.size
                        and gray.size <= 65536 and w >= 8 * height
                        and _fits(w, h, 4) and gray[ink].mean() >= (100 if height <= 6 else 120)
                        and (height <= 6 or gray[ink].mean() >= 130
                             or (not legacy and np.ptp(frame, axis=2).max() <= 100))):
                    # Clean monochrome rendering benefits from the original
                    # wider-stem profile. Compression noise breaks flat whites.
                    if (not np.ptp(frame, axis=2).any() and (gray == 255).mean() > .6
                            and (legacy or not _quantized_blocks(gray))):
                        from dataclasses import replace
                        from .adaptive import _desktop_input
                        mono = _desktop_input(frame, height)
                        if mono is not None:
                            image, plan = mono
                            return image, replace(plan, requested="small-text")
                    try:
                        pixels, reason, sx, scale = _stroke_view(frame, gray, ink, height, legacy=legacy)
                        if sx != scale:
                            horizontal = sx
                    except FileNotFoundError:
                        pass  # Missing optional filter weights. Use mild sharpening.
        # A small coloured badge has too few stems for the desktop filter.
        # Treat it as a single label and avoid widening isolated punctuation.
        if low_contrast or (not light and height and height >= 8):
            scale, reason, pixels = 4, "small-text-contrast", frame
            horizontal = None
        elif w < 3 * h and w < 96 and np.ptp(frame, axis=2).max() >= 96:
            scale, reason = (2, "small-text-label") if h < 20 else (4, "small-text-contrast")
    while not _fits(w, h, scale):
        scale -= 1
        reason = "small-text-bounded"
    enlarged = cv2.resize(pixels, (w * (horizontal or scale), h * scale), interpolation=cv2.INTER_CUBIC)
    if reason in ("small-text-sharp", "small-text-contrast"):
        from PIL import Image, ImageFilter
        amount = 100 if reason == "small-text-sharp" else 180
        enlarged = np.asarray(Image.fromarray(enlarged).filter(
            ImageFilter.UnsharpMask(radius=2, percent=amount, threshold=2)))
    fill = tuple(int(v) for v in frame[0, 0]) if gray[0, 0] < 128 else (255, 255, 255)
    padded = cv2.copyMakeBorder(enlarged, 32, 32, 32, 32, cv2.BORDER_CONSTANT, value=fill)
    return padded, ImagePlan("small-text", "enlarge", reason, height, scale, 32, (w, h),
                             horizontal_scale=horizontal)
