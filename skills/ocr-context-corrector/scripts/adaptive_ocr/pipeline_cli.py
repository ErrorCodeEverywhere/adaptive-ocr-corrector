"""Prepare PNGs, review existing text or run a selected installed reader."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from . import __version__
from .image import OCR
from .pipeline import MODES, Pipeline, postprocess_text, preprocess_image


def _summary(result):
    return {key: value for key, value in (
        ("raw",result.raw), ("reading",result.reading), ("text",result.text),
        ("review_required",result.review_required), ("warnings",result.warnings),
        ("findings",[asdict(f) for f in result.findings]),
        ("plan",asdict(result.plan) if result.plan else None),
        ("timings_ms",result.timings_ms))}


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
    correct.add_argument("--protect", type=int, nargs=2, action="append", metavar=("START","END"))
    run = steps.add_parser("run", help="Use an existing reader without setup or fallback")
    run.add_argument("source", type=Path)
    run.add_argument("--engine", choices=("windows","tesseract"), required=True)
    run.add_argument("--executable", type=Path, help="Path to the installed Tesseract executable")
    run.add_argument("--language")
    run.add_argument("--mode", choices=MODES)
    run.add_argument("--no-correction", action="store_true")
    for step in (correct,run):
        step.add_argument("--text", action="store_true", help="Write only the preview")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            image = preprocess_image(args.source, mode=args.mode)
            image.save(args.output)
            payload = {"plan":asdict(image.plan), "timings_ms":{"preprocess":image.elapsed_ms}}
        elif args.action == "correct":
            data = sys.stdin.buffer.read() if args.source == "-" else Path(args.source).read_bytes()
            payload = _summary(postprocess_text(data.decode("utf-8-sig"), protected_spans=args.protect or ()))
        else:
            if args.engine == "tesseract":
                if not args.executable:
                    parser.error("Supply --executable for native Tesseract")
                reader = OCR.tesseract(args.executable.resolve(), language=args.language)
            else:
                if args.executable or args.language:
                    parser.error("--executable and --language require --engine tesseract")
                reader = OCR.windows()
            selected = args.mode or ("windows" if args.engine == "windows" else "auto")
            with reader, Pipeline(reader, preprocessing=selected, correction=not args.no_correction) as pipe:
                payload = _summary(pipe.run(args.source))
        if getattr(args,"text",False):
            sys.stdout.buffer.write(payload["text"].encode("utf8"))
        else:
            sys.stdout.buffer.write((json.dumps(payload, ensure_ascii=False, indent=2)+"\n").encode("utf8"))
    except (ValueError, OSError, TypeError, ImportError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
