"""Prepare PNGs, review existing text or run a selected installed reader."""
import argparse
from contextlib import nullcontext
from dataclasses import asdict
import json
from pathlib import Path
import sys

from . import __version__
from .image import OCR
from .local_service import LocalOCRService
from .ocr_export import OCRExport
from .pipeline import MODES, Pipeline, preprocess_image


def _summary(result):
    summary = {key: value for key, value in (
        ("raw",result.raw), ("reading",result.reading), ("text",result.text),
        ("review_required",result.review_required), ("warnings",result.warnings),
        ("findings",[asdict(f) for f in result.findings]),
        ("plan",asdict(result.plan) if result.plan else None),
        ("timings_ms",result.timings_ms))}
    if isinstance(result.recognition, OCRExport) and result.recognition.lines:
        summary["lines"] = [asdict(line) for line in result.recognition.lines]
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    steps = parser.add_subparsers(dest="action", required=True)
    prepare = steps.add_parser("prepare", help="Write a new PNG without starting an OCR engine")
    prepare.add_argument("source", type=Path)
    prepare.add_argument("output", type=Path)
    prepare.add_argument("--mode", choices=MODES, default="auto")
    correct = steps.add_parser("correct", help="Review UTF-8 text without image dependencies")
    correct.add_argument("source", help="UTF-8 file or - for standard input")
    correct.add_argument("--format", choices=("text","json","tsv"), default="text")
    correct.add_argument("--protect", type=int, nargs=2, action="append", metavar=("START","END"))
    run = steps.add_parser("run", help="Use an existing reader without setup or fallback")
    run.add_argument("source", type=Path)
    run.add_argument("--engine", choices=("windows","tesseract","local"), required=True)
    run.add_argument("--port", type=int, help="Explicit port on 127.0.0.1")
    run.add_argument("--path", help="Local service route, default /ocr")
    run.add_argument("--request-format", choices=("png","base64"))
    run.add_argument("--response-format", choices=("text","json","tsv"))
    run.add_argument("--executable", type=Path, help="Path to the installed Tesseract executable")
    run.add_argument("--language")
    run.add_argument("--mode", choices=MODES)
    run.add_argument("--no-correction", action="store_true")
    run.add_argument("--compare-direct", action="store_true",
                     help="Also send the original image to the same reader for comparison")
    for step in (correct,run):
        step.add_argument("--evaluate", action="store_true", help="Include stage changes and timing")
        step.add_argument("--reference", type=Path, help="Score against a UTF-8 reference file")
        step.add_argument("--text-path", help="Dot-separated JSON field, e.g. data.0.text")
        step.add_argument("--text", action="store_true", help="Write only the preview")
    args = parser.parse_args()
    try:
        compare = getattr(args, "compare_direct", False)
        reference = getattr(args, "reference", None)
        evaluate = compare or reference is not None or getattr(args, "evaluate", False)
        if evaluate and args.text:
            parser.error("Evaluation requires JSON output. Omit --text")
        if reference is not None:
            reference = reference.read_text(encoding="utf-8-sig")
        if args.action == "prepare":
            image = preprocess_image(args.source, mode=args.mode)
            image.save(args.output)
            payload = {"plan":asdict(image.plan), "timings_ms":{"preprocess":image.elapsed_ms}}
        elif args.action == "correct":
            data = sys.stdin.buffer.read() if args.source == "-" else Path(args.source).read_bytes()
            options = dict(format=args.format, text_path=args.text_path, protected_spans=args.protect or ())
            if evaluate:
                measured = Pipeline().evaluate_result(data, reference, **options)
            else:
                payload = _summary(Pipeline().correct_result(data, **options))
        else:
            if args.engine != "local" and any(v is not None for v in (
                    args.port, args.path, args.request_format, args.response_format, args.text_path)):
                parser.error("Local service options require --engine local")
            if args.engine != "tesseract" and (args.executable or args.language):
                parser.error("--executable and --language require --engine tesseract")
            if args.engine == "local":
                reader = nullcontext(LocalOCRService(args.port, path=args.path or "/ocr",
                    request_format=args.request_format or "png", response_format=args.response_format or "json",
                    text_path=args.text_path))
            elif args.engine == "tesseract":
                if not args.executable:
                    parser.error("Supply --executable for native Tesseract")
                reader = OCR.tesseract(args.executable.resolve(), language=args.language)
            else:
                reader = OCR.windows()
            selected = args.mode or ("windows" if args.engine == "windows" else "auto")
            with reader as engine, Pipeline(engine, preprocessing=selected, correction=not args.no_correction,
                                            input_format="png" if args.engine=="local" else "bgr") as pipe:
                if evaluate:
                    measured = pipe.evaluate(args.source, reference, compare_direct=compare)
                else:
                    payload = _summary(pipe.run(args.source))
        if evaluate:
            payload = _summary(measured.result)
            payload["evaluation"] = measured.report.to_dict()
        if getattr(args,"text",False):
            sys.stdout.buffer.write(payload["text"].encode("utf8"))
        else:
            sys.stdout.buffer.write((json.dumps(payload, ensure_ascii=False, indent=2)+"\n").encode("utf8"))
    except (ValueError, OSError, TypeError, ImportError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
