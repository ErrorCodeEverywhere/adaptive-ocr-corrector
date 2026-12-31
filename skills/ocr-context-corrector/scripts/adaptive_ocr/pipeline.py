"""Composable local image preparation, caller-owned recognition and text review."""
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter
from typing import Mapping, Optional

from .api import Corrector
from .english import Finding, review_english
from .evaluation import Evaluation, evaluate_stages, _reference
from .image import ImagePlan, OCR, _frame, _prepare, _warnings, plan_image
from .router import OCRRouter
from .ocr_export import OCRExport, parse_ocr_output


def _ms(start):
    return (perf_counter()-start)*1000


@dataclass(frozen=True)
class PreparedImage:
    """A caller-owned uint8 BGR frame. Map boxes back with plan.source_box()."""
    image: object = field(repr=False)
    plan: ImagePlan
    elapsed_ms: float

    def png(self):
        import cv2
        ok, data = cv2.imencode(".png", self.image)
        if not ok:
            raise ValueError("PNG encoding failed")
        return data.tobytes()

    def save(self, destination):
        """Write a new PNG. Never overwrite a source or existing file."""
        path = Path(destination)
        if path.suffix.lower() != ".png":
            raise ValueError("Use a .png output file")
        data = self.png()
        with path.open("xb") as out:
            out.write(data)
        return path


@dataclass(frozen=True)
class PipelineResult:
    """Findings refer to the pre-correction reading, which can differ from raw."""
    raw: str
    reading: str
    text: str
    findings: tuple
    warnings: tuple
    review_required: bool
    timings_ms: dict
    plan: Optional[ImagePlan] = None
    recognition: object = field(default=None, repr=False)
    review_evidence: Optional[dict] = None


@dataclass(frozen=True)
class EvaluatedResult:
    result: PipelineResult = field(repr=False)
    report: Evaluation
    direct: Optional[PipelineResult] = field(default=None, repr=False)


MODES = ("auto", "direct", "pad", "enlarge", "windows", "small-text")


def _pipeline_frame(source, *, small_text=False):
    """Additional formats are normalized only at the Pipeline boundary."""
    from io import BytesIO
    import numpy as np
    from PIL import Image
    from .image import _LIMIT, _pil_frame
    if small_text and isinstance(source, (str, Path, bytes)):
        from PIL import ImageOps
        with Image.open(BytesIO(source) if isinstance(source, bytes) else source,
                        formats=["PNG", "JPEG"]) as img:
            if img.width * img.height > _LIMIT or getattr(img, "n_frames", 1) != 1:
                raise ValueError("Use one frame of at most 16 million pixels")
            if img.getexif().get(274, 1) not in range(2, 9):
                return _pil_frame(img)
            return _pil_frame(ImageOps.exif_transpose(img))
    if isinstance(source, bytes):
        with Image.open(BytesIO(source), formats=["PNG"]) as img:
            return _pil_frame(img)
    if isinstance(source, Image.Image):
        return _pil_frame(source)
    if (isinstance(source,np.ndarray) and source.ndim == 2 and source.dtype == np.uint8
            and 0 < source.size <= _LIMIT):
        return np.repeat(source[:,:,None],3,axis=2)
    return _frame(source)


def preprocess_image(source, *, mode="auto"):
    """Prepare PNG (also JPEG in small-text), Pillow or uint8 grayscale/BGR input."""
    if mode not in MODES:
        raise ValueError("Unknown preprocessing mode")
    start = perf_counter()
    if isinstance(source, PreparedImage):
        return source
    import cv2
    from .image import _LIMIT
    frame = _pipeline_frame(source, small_text=mode == "small-text")
    if mode == "small-text":
        from .small_text import prepare
        pixels, plan = prepare(frame)
        return PreparedImage(pixels, plan, _ms(start))
    h, w = frame.shape[:2]
    if mode == "windows":
        from .adaptive import _classify, _desktop_input, _small_text_input
        task, height, _ = _classify(frame, "auto")
        if (task == "text" and height is not None and height <= 18
                and 3*max(w,h)+64 <= 4096 and (3*w+64)*(3*h+64) <= _LIMIT):
            prepared = _desktop_input(frame, height)
            if prepared is None and height <= 9:
                prepared = _small_text_input(frame, height)
            if prepared is not None:
                pixels, plan = prepared
                return PreparedImage(pixels, plan, _ms(start))
        mode = "enlarge" if (2*w+64)*(2*h+64) <= _LIMIT and 2*max(w,h)+64 <= 4096 else "direct"
    plan = plan_image(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).tobytes(), w, h, mode=mode)
    pixels = _prepare(frame, plan)
    if pixels is frame:
        pixels = frame.copy()
    return PreparedImage(pixels, plan, _ms(start))


def postprocess_text(text, *, corrector=None, protected_spans=(), terms=None):
    """Review a single immutable text snapshot without loading an image or reader."""
    if not isinstance(text, str):
        raise TypeError("Expected OCR text")
    start = perf_counter()
    spans = list(protected_spans)
    findings = []
    if corrector is not None:
        project = corrector.correct_text(text, protected_spans=spans)
        for edit in project.edits:
            begin, end = edit["start"], edit["end"]
            # Give explicit project decisions priority over general spelling.
            spans.append((begin, end))
            findings.append(Finding(begin, end, edit["raw"], edit["text"],
                                    "suggestion" if edit["applied"] else "review",
                                    edit["basis"], tuple(edit.get("evidence", ()))))
    general = review_english(text, protected_spans=spans, terms=terms)
    # A confirmed keep has no edit, so it cannot be found among project.edits.
    # Consult only the positions where the English pass has an opinion.
    if corrector is not None and general.findings:
        from .passage import neighbors, tokenize
        tokens = list(tokenize(text, spans))
        positions = {token.start:i for i,token in enumerate(tokens)}
        for item in general.findings:
            i = positions[item.start]
            context = neighbors(tokens, text, i, 1)
            decision = corrector.correct(item.raw, context=context)
            if decision.status != "keep":
                findings.append(item)
    else:
        findings.extend(general.findings)
    findings.sort(key=lambda item: item.start)
    parts = []
    cursor = 0
    for item in findings:
        if item.status == "suggestion":
            if item.start < cursor or text[item.start:item.end] != item.raw:
                raise ValueError("Inconsistent edit offsets")
            parts.extend((text[cursor:item.start], item.proposed))
            cursor = item.end
    preview = "".join(parts) + text[cursor:]
    flags = _warnings(text)
    return PipelineResult(text, text, preview, tuple(findings), flags,
                          bool(findings or flags or not text.strip()), {"postprocess": _ms(start)})


def _get(value, name, default):
    if isinstance(value, Mapping):
        return value.get(name, default)
    return getattr(value, name, default)


def _reading(value, extract):
    if extract is not None:
        text = extract(value)
    elif hasattr(value,"txts") or (isinstance(value,tuple) and len(value)==2 and
            (value[0] is None or (isinstance(value[0],list) and
             (not value[0] or (isinstance(value[0][0],(list,tuple)) and len(value[0][0])==3)))) and
            (value[1] is None or isinstance(value[1],(float,int,list,tuple)))):
        from .external import rapid_rows
        text = "\n".join(entry[1] for entry in rapid_rows(value))
    elif isinstance(value, str):
        text = value
    elif isinstance(value, (tuple, list)) and all(isinstance(line, str) for line in value):
        text = "\n".join(value)
    elif isinstance(value, (tuple, list)) and all(
            isinstance(row, (list,tuple)) and len(row)==3 and isinstance(row[1],str) for row in value):
        text = "\n".join(row[1] for row in value)
    elif isinstance(value, Mapping) and "text" not in value and ("rec_texts" in value or "lines" in value):
        text = parse_ocr_output(value).text
    else:
        text = _get(value, "text", None)
    if not isinstance(text, str):
        raise TypeError("Reader must return text, lines or a text field. Supply extract_text for custom results.")
    raw = _get(value, "raw", text)
    return (raw if isinstance(raw, str) else text), text


class Pipeline:
    """Use a reader already configured by the caller. Never install or switch engines."""

    def __init__(self, engine=None, *, preprocessing=True, correction=True, learning=False,
                 corrector=None, extract_text=None, input_format="bgr", review_policy="legacy"):
        if isinstance(preprocessing, bool):
            preprocessing = "auto" if preprocessing else False
        elif preprocessing not in MODES:
            raise ValueError("Unknown preprocessing mode")
        if type(correction) is not bool or type(learning) is not bool:
            raise ValueError("Use booleans for correction and learning")
        if extract_text is not None and not callable(extract_text):
            raise TypeError("extract_text must be callable")
        if input_format not in ("bgr", "rgb", "pil", "png", "path"):
            raise ValueError("Unknown engine input format")
        if review_policy not in ("legacy","shared"):
            raise ValueError("Expected review_policy='legacy' or 'shared'")
        if review_policy == "shared":
            if not isinstance(engine, OCR) or getattr(engine.engine,"backend",None)!="windows":
                raise ValueError("Shared review requires a fixed Windows reader (OCR.windows())")
            if preprocessing!="auto" or extract_text is not None or input_format!="bgr":
                raise ValueError("Shared review owns preprocessing and text extraction")
        self.review_policy = review_policy
        self.engine = engine
        self.preprocessing = preprocessing
        self.correction = correction
        self.learning = learning
        self.input_format = input_format
        self.extract_text = extract_text
        self._owns_project = learning and corrector is None
        self.corrector = Corrector("pipeline") if self._owns_project else corrector

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        # The user's OCR, router and project may also serve other pipelines.
        if self._owns_project:
            self.corrector.close()
            self._owns_project = False

    def learn(self, raw, correct, *, cues, source, occurrence_id=None):
        if not self.learning:
            raise ValueError("Enable learning to record confirmed corrections")
        return self.corrector.learn(raw, correct, cues=cues, source=source, occurrence_id=occurrence_id)

    def retract(self, occurrence_id):
        if not self.learning:
            raise ValueError("Enable learning to retract feedback")
        self.corrector.retract(occurrence_id)

    def preprocess(self, source, *, mode=None):
        selected = self.preprocessing if mode is None else mode
        return preprocess_image(source, mode="direct" if selected is False else selected)

    def correct_text(self, text, *, protected_spans=(), terms=None):
        return postprocess_text(text, corrector=self.corrector, protected_spans=protected_spans, terms=terms)

    def correct_result(self, data, *, format="json", text_path=None, protected_spans=(), terms=None):
        """Review existing OCR output, preserving metadata without making an OCR call."""
        start = perf_counter()
        result = data if isinstance(data, OCRExport) else parse_ocr_output(
            data, format=format, text_path=text_path)
        return self._finish(result, None, {"import":_ms(start)}, protected_spans, terms,
                            extract=None, correct=True)

    def evaluate(self, source, reference=None, *, compare_direct=False, protected_spans=(),
                 terms=None, strict_review=False):
        """Run once. Only an explicit comparison sends the original image to the same reader again."""
        _reference(reference)
        if type(compare_direct) is not bool:
            raise TypeError("compare_direct must be a boolean")
        if compare_direct:
            if (isinstance(self.engine, OCRRouter) or isinstance(source, PreparedImage)
                    or self.preprocessing in (False, "direct")):
                raise ValueError("Direct comparison requires an original image and one preprocessing reader")
            source = _pipeline_frame(source, small_text=self.preprocessing == "small-text")
        spans = tuple(protected_spans)
        result = self.run(source, protected_spans=spans, terms=terms, strict_review=strict_review)
        direct = None
        if compare_direct:
            baseline = Pipeline(self.engine, preprocessing="direct", correction=False,
                                input_format=self.input_format, extract_text=self.extract_text)
            direct = baseline.run(source)
        return self._evaluate(result, reference, spans, terms, direct)

    def evaluate_result(self, data, reference=None, *, format="json", text_path=None,
                        protected_spans=(), terms=None):
        """Score an existing OCR export without reading an image or updating a project."""
        spans = tuple(protected_spans)
        result = self.correct_result(data, format=format, text_path=text_path,
                                     protected_spans=spans, terms=terms)
        return self._evaluate(result, reference, spans, terms)

    def _evaluate(self, result, reference, spans, terms, direct=None):
        stages = {}
        timings = dict(result.timings_ms)
        if direct is not None:
            stages["direct"] = direct.raw
            timings["direct_ocr"] = direct.timings_ms["ocr"]
        stages["raw"] = result.raw
        if result.reading != result.raw:
            stages["reading"] = result.reading
        if "postprocess" in timings:
            if self.corrector is None:
                stages["general"] = result.text
            else:
                if getattr(result.plan, "requested", None) == "small-text":
                    from .small_text import identifier_lines
                    spans = (*spans, *identifier_lines(result.reading))
                general = postprocess_text(result.reading, protected_spans=spans, terms=terms)
                stages["general"] = general.text
                stages["project"] = result.text
                timings["general_only"] = general.timings_ms["postprocess"]
        return EvaluatedResult(result, evaluate_stages(stages, reference, timings_ms=timings), direct)

    def _invoke(self, fn, prepared):
        if self.input_format == "path":
            from tempfile import TemporaryDirectory
            with TemporaryDirectory() as folder:
                return fn(str(prepared.save(Path(folder)/"input.png")))
        if self.input_format == "png":
            return fn(prepared.png())
        if self.input_format == "pil":
            from PIL import Image
            return fn(Image.fromarray(prepared.image[:,:,::-1]))
        if self.input_format == "rgb":
            return fn(prepared.image[:,:,::-1].copy())
        return fn(prepared.image.copy())

    def run(self, source, *, protected_spans=(), terms=None, strict_review=False):
        """Preserve reader evidence. Shared review opts into Windows adaptive routing."""
        if self.engine is None:
            raise ValueError("Supply an existing engine for run(), or use a standalone stage")
        if type(strict_review) is not bool:
            raise TypeError("strict_review must be a boolean")
        timings = {}
        plan = None
        engine = self.engine
        if self.review_policy == "shared":
            if isinstance(source, PreparedImage):
                raise ValueError("Shared review requires an unprepared image")
            from dataclasses import replace
            from .page_review import review_windows
            frame = _pipeline_frame(source)
            start = perf_counter()
            result, evidence = review_windows(engine, frame, strict_review=strict_review)
            timings["ocr"] = _ms(start)
            out = self._finish(result, None, timings, protected_spans, terms,
                               extract=None, correct=self.correction)
            return replace(out, review_evidence=evidence,
                           warnings=tuple(dict.fromkeys(out.warnings)))
        if isinstance(engine, OCRRouter):
            if self.preprocessing != "auto" or isinstance(source, PreparedImage):
                raise ValueError("OCRRouter owns its page preprocessing. Pass an unprocessed page in auto mode.")
            start = perf_counter()
            result = engine.read_page(_pipeline_frame(source), smart=True, strict_review=strict_review)
        elif isinstance(engine, OCR) and self.preprocessing == "auto" and not isinstance(source, PreparedImage):
            # Respect the caller's configured mode, including local retries.
            start = perf_counter()
            result = engine.read(_pipeline_frame(source))
            plan = result.plan
        else:
            native = isinstance(engine, OCR)
            if not native and not callable(engine) and self.extract_text is None and any(
                    callable(getattr(engine, k, None)) for k in ("read_lines", "read_region", "predict")):
                engine = OCR(engine)
                native = True
            fn = engine if callable(engine) else getattr(engine, "read", None)
            if not callable(fn):
                fn = getattr(engine, "readtext", None)
            if not callable(fn):
                fn = getattr(engine, "recognize", None)
            if not callable(fn) and self.extract_text is not None:
                fn = getattr(engine, "predict", None)
            if not callable(fn):
                raise TypeError("Provide a reader, a callback or a supported predictor")
            if self.preprocessing is False and not isinstance(source, PreparedImage):
                start = perf_counter()
                result = fn(_pipeline_frame(source), mode="direct") if native else fn(source)
                plan = _get(result, "plan", None)
            else:
                prepared = self.preprocess(source)
                plan = prepared.plan
                if not isinstance(source, PreparedImage):
                    timings["preprocess"] = prepared.elapsed_ms
                start = perf_counter()
                result = fn(prepared.image.copy(), mode="direct") if native else self._invoke(fn, prepared)
        timings["ocr"] = _ms(start)
        return self._finish(result, plan, timings, protected_spans, terms,
                            extract=self.extract_text, correct=self.correction)

    def _finish(self, result, plan, timings, protected_spans, terms, *, extract, correct):
        raw, reading = _reading(result, extract)
        flags = _get(result, "warnings", ()) or ()
        if isinstance(flags, str):
            flags = (flags,)
        flags = tuple(flags) + _warnings(reading)
        if getattr(plan, "requested", None) == "small-text":
            from .small_text import identifier_lines
            flags += ("check-small-text",)
            codes = identifier_lines(reading)
            if codes:
                flags += ("check-identifier",)
                protected_spans = (*protected_spans, *codes)
        review = bool(_get(result, "review_required", False) or not reading.strip() or raw != reading)
        text, findings = reading, ()
        if correct:
            corrected = self.correct_text(reading, protected_spans=protected_spans, terms=terms)
            text, findings = corrected.text, corrected.findings
            timings.update(corrected.timings_ms)
            review = review or corrected.review_required
        flags = tuple(dict.fromkeys(flags))
        return PipelineResult(raw, reading, text, findings, flags, bool(flags or review), timings, plan, result)
