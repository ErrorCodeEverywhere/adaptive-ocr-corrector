"""Local image entry point. Import optional image libraries only when needed."""
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import median
from typing import Optional
import os
import re

from .layout import ink_bands, _height
from .paddle_layout import paddle_lines, review_lines

_MODES = ("auto", "direct", "enlarge", "pad", "pad_review", "review", "enlarge_review")
_LIMIT = 16_000_000


@dataclass(frozen=True)
class ImagePlan:
    requested: str
    selected: str
    reason: str
    ink_height: Optional[float]
    scale: int
    padding: int
    source_size: tuple
    edge_space: Optional[int] = None
    center_gutter: bool = False
    horizontal_scale: Optional[int] = None

    def source_box(self, box):
        """Convert a half-open working-image rectangle to source pixel bounds."""
        from .layout import _box
        box = _box(box)
        def edge(i):
            offset = box[i]-self.padding
            factor = (self.horizontal_scale or self.scale) if i%2 == 0 else self.scale
            pixel = (offset + (factor-1 if i>=2 else 0))//factor
            return min(self.source_size[i%2], max(0,pixel))
        return tuple(edge(i) for i in range(4))


@dataclass(frozen=True)
class ImageResult:
    raw: str
    text: str
    plan: ImagePlan
    lines: tuple
    layout: object
    review_required: bool
    warnings: tuple = ()


def _warnings(text):
    # A model number can also contain these characters. Never replace a digit.
    if re.search(r"(?<![\w.])[0-9]+[OoIl]+[0-9]+(?!\w)",text):
        return ("check-numeric-lookalike",)
    return ()


def _has_gutter(gray, width, bands, size):
    """Require a continuous central gap and several lines spanning both sides."""
    if len(bands) < 5 or width < 22*size:
        return False
    left, right = width//3, width-width//3
    wide = [b for b in bands if b[0] < left and b[2] > right]
    if len(wide) < max(5, len(bands)*.7):
        return False
    # Pack thresholded columns in bytes. OR across rows preserves any dark ink.
    mask = bytes(int(i < 177) for i in range(256))
    occupied = 0
    for _, top, _, bottom in wide:
        for y in range(top, bottom):
            strip = gray[y*width+left:y*width+right]
            occupied |= int.from_bytes(strip.translate(mask), "little")
    columns = occupied.to_bytes(right-left, "little")
    return bytes(max(3, round(.8*size))) in columns


def plan_image(gray, width, height, *, mode="auto"):
    """Decide before OCR. No model output or target text enters this decision."""
    if mode not in _MODES:
        raise ValueError("Unknown image mode")
    if type(width) is not int or type(height) is not int or min(width,height)<1 or width*height>_LIMIT:
        raise ValueError("Image dimensions must be positive and at most 16 million pixels in total")
    bands = ink_bands(gray,width,height)
    heights = [b[3]-b[1] for b in bands if b[2]-b[0] >= 2*(b[3]-b[1])]
    size = float(median(heights)) if heights else None
    fits = (width*2+64)*(height*2+64) <= _LIMIT
    fits_pad = (width+64)*(height+64) <= _LIMIT
    usable = [b for b in bands if b[2]-b[0] >= 2*_height(b)]
    edge = min(usable[0][1], height-usable[-1][3]) if usable else None
    gutter = bool(size and size <= 9 and _has_gutter(gray, width, usable, size))
    selected, reason = mode, "explicit"
    if mode == "auto":
        selected, reason = "review", "original-size"
        if not heights:
            reason = "no-clear-lines"
        elif len(usable) >= 2:
            # Keep normally sized text unchanged unless ink is extremely
            # close to the boundary. Even padding can perturb a correct read.
            tight = edge <= 2 and width >= 8*size
            if size <= 9 and not gutter:
                if fits:
                    selected, reason = "enlarge_review", "small-text"
                elif fits_pad and tight:
                    selected, reason = "pad_review", "padding-fallback"
                else:
                    reason = "size-limit"
            elif tight and size <= 16:
                if fits_pad:
                    selected, reason = "pad_review", "column-gutter" if gutter else "tight-edge"
                else:
                    reason = "size-limit"
            elif gutter:
                reason = "column-gutter"
    enlarge = selected in ("enlarge","enlarge_review")
    padded = selected in ("pad","pad_review") or enlarge
    if (enlarge and not fits) or (padded and not fits_pad):
        raise ValueError("Prepared frame exceeds the pixel limit")
    return ImagePlan(mode,selected,reason,size,2 if enlarge else 1,
                     32 if padded else 0,(width,height),edge,gutter)


def _frame(source):
    import numpy as np
    if isinstance(source,(str,os.PathLike)):
        from PIL import Image
        with Image.open(Path(source),formats=["PNG"]) as img:
            return _pil_frame(img)
    if (not isinstance(source,np.ndarray) or source.ndim!=3 or source.shape[2]!=3
            or source.dtype!=np.uint8 or not 0 < source.shape[0]*source.shape[1] <= _LIMIT):
        raise ValueError("Supply a local PNG path or a uint8 BGR image")
    return np.ascontiguousarray(source)


def _pil_frame(img):
    import numpy as np
    from PIL import Image
    if not 0 < img.width*img.height <= _LIMIT or getattr(img,"n_frames",1)!=1:
        raise ValueError("Use one frame of at most 16 million pixels")
    # Most scans are opaque. Avoid allocating an RGBA image, a white
    # background and a separate alpha mask for an already opaque page.
    if "transparency" not in img.info:
        if img.mode=="RGB":
            return np.asarray(img)[:, :, ::-1].copy()
        if img.mode=="L":
            return np.broadcast_to(np.asarray(img)[:, :, None], (img.height,img.width,3)).copy()
    rgba=img.convert("RGBA")
    paper=Image.new("RGB",img.size,"white")
    paper.paste(rgba,mask=rgba.getchannel("A"))
    return np.array(paper)[:,:,::-1].copy()


def _prepare(frame,plan):
    if not plan.padding:
        return frame
    if plan.scale==1:
        import cv2
        border=plan.padding
        return cv2.copyMakeBorder(frame, border, border, border, border,
                                  cv2.BORDER_CONSTANT, value=(255,255,255))
    import numpy as np
    from PIL import Image, ImageOps
    src=Image.fromarray(frame)
    enlarged=src.resize((src.width*plan.scale,src.height*plan.scale),Image.Resampling.BICUBIC)
    return np.array(ImageOps.expand(enlarged,border=plan.padding,fill=(255,255,255)))


class OCR:
    """Reuse one initialized local first-pass model and an optional line reader."""

    def __init__(self, engine, *, recognizer=None, mode="auto"):
        if mode not in _MODES or not any(callable(getattr(engine, k, None)) for k in ("predict", "read_lines", "read_region")):
            raise ValueError("Use an initialized predictor and a supported image mode")
        if recognizer is not None and not callable(getattr(recognizer,"predict",None)):
            raise ValueError("Expected a line recognizer with predict()")
        if callable(getattr(engine, "read_region", None)) and recognizer is not None:
            raise ValueError("Region models do not provide line geometry for retries")
        self.engine=engine
        self.recognizer=recognizer
        self.mode=mode

    @classmethod
    def vision(cls, engine, *, port, api_key=None, mode="auto", timeout=120, max_tokens=384):
        """Connect to an existing trusted local vision server for one English region."""
        from .vision import LocalVision
        return cls(LocalVision(engine, port, api_key, timeout, max_tokens), mode=mode)

    @classmethod
    def from_gguf(cls, engine, *, server, model_dir, mode="auto", timeout=120, max_tokens=384):
        """Return a context manager that owns a local llama-server process."""
        from .vision_server import managed_ocr
        return managed_ocr(cls, engine, server=server, model_dir=model_dir, mode=mode,
                           timeout=timeout, max_tokens=max_tokens)

    @classmethod
    def windows(cls, *, mode="auto", recognizer=None):
        """Reuse Windows OCR in a with block. No second engine by default."""
        from .engines import windows_ocr
        return cls(windows_ocr(), mode=mode, recognizer=recognizer)

    @classmethod
    def rapidocr(cls, reader, *, mode="auto"):
        """Wrap an existing RapidOCR instance without creating or closing it."""
        from .external import ExistingReader
        return cls(ExistingReader("rapidocr", reader), mode=mode)

    @classmethod
    def easyocr(cls, reader, *, mode="auto"):
        """Wrap an existing EasyOCR Reader without changing its configuration."""
        from .external import ExistingReader
        return cls(ExistingReader("easyocr", reader), mode=mode)

    @classmethod
    def umi(cls, port=1224, *, timeout=30, mode="auto"):
        """Use a trusted local Umi-OCR API. No external host or automatic launch."""
        from .external import UmiReader
        return cls(UmiReader(port,timeout=timeout),mode=mode)

    @classmethod
    def tesseract(cls, executable, *, language=None, mode="auto"):
        """Use an installed native Tesseract executable, keeping its language data."""
        from .native_tesseract import NativeTesseract
        return cls(NativeTesseract(executable, language=language), mode=mode)

    @classmethod
    def tesseract_js(cls, module_dir, language_file, *, mode="auto", recognizer=None):
        """Reuse a local Node worker in a with block. No downloads."""
        from .engines import tesseract_js
        return cls(tesseract_js(module_dir, language_file), mode=mode, recognizer=recognizer)

    def close(self):
        from .engines import _Worker
        if isinstance(self.engine, _Worker):
            self.engine.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    @classmethod
    def from_local(cls, detection_dir, recognition_dir, *, mode="auto", threads=4, enable_mkldnn=True):
        """Use trusted PP-OCRv5 mobile directories already present on this machine."""
        if mode not in _MODES or type(threads) is not int or not 1<=threads<=64:
            raise ValueError("Check mode and CPU thread count")
        for directory in (detection_dir,recognition_dir):
            if not all((Path(directory)/n).is_file() for n in
                       ("inference.json","inference.pdiparams","inference.yml")):
                raise ValueError("Expected complete local Paddle model directories")
        from paddleocr import PaddleOCR, TextRecognition
        opts=dict(device="cpu",cpu_threads=threads,enable_mkldnn=enable_mkldnn)
        name="en_PP-OCRv5_mobile_rec"
        engine=PaddleOCR(text_detection_model_name="PP-OCRv5_mobile_det",
                         text_recognition_model_name=name,
                         text_detection_model_dir=str(detection_dir),
                         text_recognition_model_dir=str(recognition_dir),
                         use_doc_orientation_classify=False,use_doc_unwarping=False,
                         use_textline_orientation=False,**opts)
        reader=None if mode in ("direct","enlarge","pad") else TextRecognition(
            model_name=name,model_dir=str(recognition_dir),**opts)
        return cls(engine,recognizer=reader,mode=mode)

    def cross_check_value(self, source, other, *, expected_unit=None, decimal_places=None,
                          decimal_mark=".", max_retries=2, protected_boxes=()):
        """Audit the same numeric crop with a second local engine."""
        from .cross import cross_check_value
        return cross_check_value(self, other, source, expected_unit=expected_unit,
                                 decimal_places=decimal_places, decimal_mark=decimal_mark,
                                 max_retries=max_retries, protected_boxes=protected_boxes)

    def read_value(self, source, *, expected_unit=None, decimal_places=None, decimal_mark=".",
                   max_retries=2, protected_boxes=()):
        """Compare a numeric field with alternate views without replacing the original."""
        from .values import read_value
        return read_value(self, source, expected_unit=expected_unit, max_retries=max_retries,
                          decimal_places=decimal_places, decimal_mark=decimal_mark,
                          protected_boxes=protected_boxes)

    def read_table(self, source, *, max_retries=16, protected_boxes=(), smart=False):
        """Read a tightly cropped ruled table. Inspect raw, text and cells separately."""
        from .table import read_table
        return read_table(self, source, max_retries=max_retries, protected_boxes=protected_boxes, smart=smart)

    def read(self, source, *, mode=None, kind="auto", max_retries=None,
             protected_boxes=()):
        """Run one full-image pass. Retry boxes in the result use working pixels."""
        from .layout import _box
        import cv2
        chosen=self.mode if mode is None else mode
        if kind not in ("auto","text","columns","table","code") or chosen not in _MODES:
            raise ValueError("Unknown page kind or image mode")
        if max_retries is not None and (type(max_retries) is not int or max_retries<0):
            raise ValueError("Invalid retry limit")
        boxes=tuple(_box(b) for b in protected_boxes)
        frame=_frame(source)
        h,w=frame.shape[:2]
        if any(b[2]>w or b[3]>h for b in boxes):
            raise ValueError("Protected box exceeds the source frame")
        plan=plan_image(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY).tobytes(),w,h,mode=chosen)
        if callable(getattr(self.engine, "read_region", None)):
            if boxes or kind not in ("auto", "text") or max_retries not in (None, 0):
                raise ValueError("Vision OCR expects one text region. Redact before input. "
                                 "Protected boxes and line retries require a layout engine.")
            return self.engine.read_region(frame, plan)
        if chosen == "auto":
            backend = getattr(self.engine, "backend", None)
            # Padding alone perturbs Tesseract single-block segmentation.
            if backend == "tesseract-js" and plan.selected == "pad_review":
                plan = replace(plan, selected="review", padding=0, reason="tesseract-keep-size")
            # An upscaled but garbled first pass can hide gaps from the line reader.
            if (backend == "windows" and plan.selected == "enlarge_review"
                    and self.recognizer is not None and max_retries != 0):
                plan = replace(plan, selected="review", scale=1, padding=0,
                               reason="windows-native-retry")
        prepared=_prepare(frame,plan)
        if callable(getattr(self.engine, "read_lines", None)):
            from .layout import OCRLine
            lines = tuple(self.engine.read_lines(prepared))
            if not all(isinstance(line, OCRLine) for line in lines):
                raise ValueError("read_lines must return OCRLine objects")
        else:
            page, = self.engine.predict(input=prepared)
            lines = paddle_lines(page)
        if any(line.box[2] > prepared.shape[1] or line.box[3] > prepared.shape[0] for line in lines):
            raise ValueError("OCR boxes exceed image dimensions")
        raw="\n".join(x.text for x in lines)
        if plan.selected in ("direct","enlarge","pad"):
            warnings=_warnings(raw) if not boxes else ()
            return ImageResult(raw,raw,plan,lines,None,not raw.strip() or bool(warnings),warnings)
        protected=[tuple(value*plan.scale+plan.padding for value in b) for b in boxes]
        layout = review_lines(lines, prepared, kind=kind, recognizer=self.recognizer,
                              protected_boxes=protected, max_retries=max_retries)
        needs_check=(not layout.text.strip() or layout.text!=raw or bool(layout.decisions)
                     or bool(layout.flags) or bool(getattr(layout.analysis,"findings",())))
        warnings=_warnings(layout.text) if not boxes else ()
        return ImageResult(raw,layout.text,plan,lines,layout,needs_check or bool(warnings),warnings)
