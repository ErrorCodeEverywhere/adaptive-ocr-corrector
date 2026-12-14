"""Read an English PNG with a local engine. Image processing runs before recognition."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys

from .image import OCR, _MODES
from .vision import PROMPTS
from .router import OCRRouter


def _reader(args, parser):
    if args.engine != "tesseract-js" and (args.module_dir or args.language_file):
        parser.error("--module-dir and --language-file require --engine tesseract-js")
    if args.engine == "auto":
        if args.mode != "auto" or args.port is not None or args.max_retries is not None:
            parser.error("Routing uses automatic image modes and local model directories")
        if args.profiles and not args.server:
            parser.error("--profiles needs --server and --model-dir")
        if bool(args.server) != bool(args.model_dir) or not (args.server or args.detector):
            parser.error("Supply --server and --model-dir or a PP-OCRv5 detector and reader")
        return OCRRouter.from_local(server=args.server, model_dir=args.model_dir,
                                    profiles=args.profiles if args.server else [],
                                    strategy=args.strategy or "balanced",
                                    max_tokens=384 if args.max_tokens is None else args.max_tokens,
                                    detector=args.detector, reader=args.reader)
    if args.strategy or args.profiles:
        parser.error("--strategy and --profiles require --engine auto")
    if args.engine in PROMPTS:
        if args.detector or args.reader:
            parser.error("Vision models do not use --detector or --reader")
        budget = 384 if args.max_tokens is None else args.max_tokens
        if args.server or args.model_dir:
            if not args.server or not args.model_dir or args.port is not None:
                parser.error("Use --server and --model-dir together, without --port")
            return OCR.from_gguf(args.engine, server=args.server, model_dir=args.model_dir,
                                 mode=args.mode, max_tokens=budget)
        if args.port is None:
            parser.error("Supply --port or both --server and --model-dir")
        return OCR.vision(args.engine, port=args.port, api_key=os.environ.get("ADAPTIVE_OCR_LOCAL_KEY"),
                          mode=args.mode, max_tokens=budget)
    if args.port is not None or args.max_tokens is not None or args.server or args.model_dir:
        parser.error("Server options and --max-tokens require a vision model")
    if args.engine == "paddle":
        if not args.detector or not args.reader:
            parser.error("PaddleOCR requires --detector and --reader")
        return OCR.from_local(args.detector, args.reader, mode=args.mode)
    if args.detector:
        parser.error("--detector is only used by PaddleOCR")
    if args.engine == "tesseract-js" and not (args.module_dir and args.language_file):
        parser.error("Tesseract.js requires --module-dir and --language-file")
    recognizer = None
    if args.reader:
        if args.mode in ("direct", "pad", "enlarge"):
            parser.error("A secondary --reader needs a review mode")
        if not all((args.reader / f).is_file() for f in
                   ("inference.json", "inference.yml", "inference.pdiparams")):
            parser.error("Provide a complete local English PP-OCRv5 mobile reader directory")
        from paddleocr import TextRecognition
        recognizer = TextRecognition(model_name="en_PP-OCRv5_mobile_rec",
                                     model_dir=str(args.reader), device="cpu", cpu_threads=4,
                                     enable_mkldnn=True)
    if args.engine == "windows":
        return OCR.windows(mode=args.mode, recognizer=recognizer)
    return OCR.tesseract_js(args.module_dir, args.language_file,
                            mode=args.mode, recognizer=recognizer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--engine", choices=("auto", "paddle", "windows", "tesseract-js", *PROMPTS), default="paddle")
    parser.add_argument("--strategy", choices=("fast","balanced","accurate"),
                        help="Routing policy for --engine auto (default balanced)")
    parser.add_argument("--profiles", choices=tuple(PROMPTS), nargs="+",
                        help="Restrict automatic selection to these local vision profiles")
    parser.add_argument("--server", type=Path, help="Path to a trusted local llama-server executable")
    parser.add_argument("--model-dir", type=Path, help="Local vision GGUF and projector directory")
    parser.add_argument("--port", type=int, help="Trusted llama-server port on 127.0.0.1")
    parser.add_argument("--max-tokens", type=int, help="Vision output limit (default 384)")
    parser.add_argument("--detector", type=Path, help="Local Paddle detector directory")
    parser.add_argument("--reader", type=Path, help="Local Paddle line model. Optional for other engines.")
    parser.add_argument("--module-dir", type=Path, help="Trusted local node_modules/tesseract.js")
    parser.add_argument("--language-file", type=Path, help="Local eng.traineddata.gz")
    parser.add_argument("--mode", choices=_MODES, default="auto")
    parser.add_argument("--kind", choices=("auto", "columns", "table", "text", "code"), default="auto")
    parser.add_argument("--max-retries", type=int)
    parser.add_argument("--text", action="store_true", help="Print the preview only")
    args = parser.parse_args()
    if not args.image.is_file():
        parser.error("Supply an existing local PNG")
    if args.max_retries is not None and args.max_retries < 0:
        parser.error("Use a nonnegative retry budget")
    os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
    try:
        with _reader(args, parser) as reader:
            if args.engine == "auto":
                result = reader.read(args.image, kind=args.kind)
            else:
                result = reader.read(args.image, kind=args.kind, max_retries=args.max_retries)
        if args.text and args.engine in ("auto", *PROMPTS) and result.review_required:
            print("Check vision output: " + ", ".join(result.warnings or ("review-required",)),
                  file=sys.stderr)
        text = result.text if args.text else json.dumps(asdict(result), ensure_ascii=False, indent=2)
        sys.stdout.buffer.write((text + "\n").encode("utf8"))
    except (ValueError, ImportError, OSError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
