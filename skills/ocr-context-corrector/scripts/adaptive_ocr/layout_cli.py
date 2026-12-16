"""Review a single OCR block. The input never chooses a file or model."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys

from .layout import review_layout
from .paddle_layout import paddle_lines, review_paddle, review_paddle_page
from .structure import review_page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from . import __version__
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("file", help="UTF-8 line JSON or - for stdin")
    parser.add_argument("--image", type=Path, help="Local source in the OCR coordinate frame")
    parser.add_argument("--line-model", type=Path, help="Trusted, installed recognition model directory")
    parser.add_argument("--name", choices=("en_PP-OCRv5_mobile_rec", "PP-OCRv5_mobile_rec"))
    parser.add_argument("--max-retries", type=int, help="Hard limit, including failed attempts")
    parser.add_argument("--retry-weak", action="store_true")
    parser.add_argument("--dark", action="store_true", help="Light text on a dark background")
    parser.add_argument("--kind", choices=("auto", "text", "code", "columns", "table"),
                        help="Enable page review. Omit for the legacy single-block behavior")
    parser.add_argument("--divider", type=int, action="append", help="Vertical x cut in pixels")
    parser.add_argument("--mode", choices=("off", "auto", "gaps", "full", "recover"))
    parser.add_argument("--character-width", type=float, help="Monospaced character pitch in pixels")
    parser.add_argument("--no-english", action="store_true", help="Disable the page English post-pass")
    args = parser.parse_args()
    if args.kind is None and (args.mode or args.divider or args.character_width is not None or args.no_english):
        parser.error("Supply --kind for page options")
    if args.kind and args.retry_weak:
        parser.error("Use --mode full for page review")
    options = dict(kind=args.kind, dividers=args.divider or (), mode=args.mode or "auto",
                   character_width=args.character_width, max_retries=args.max_retries, english=not args.no_english)
    if bool(args.name) != bool(args.line_model):
        parser.error("Specify both --name and --line-model")
    if (args.line_model or args.dark) and not args.image:
        parser.error("Image operations require --image")
    if (args.max_retries is not None and args.max_retries < 0) or (args.retry_weak and not args.line_model):
        parser.error("Use a nonnegative budget and a local model for --retry-weak")
    model = None
    try:
        data = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        obj = json.loads(data.decode("utf-8-sig"))
        if not isinstance(obj, dict) or set(obj)-{"rec_texts", "rec_scores", "rec_boxes", "protected_boxes"}:
            raise ValueError("Expected text, scores, boxes and optional protected_boxes")
        protected = obj.get("protected_boxes", ())
        lines = paddle_lines(obj)
        if args.image is None:
            if args.kind:
                result = review_page(lines, protected_boxes=protected, **options)
            else:
                result = review_layout(lines, protected_boxes=protected)
        else:
            import cv2
            import numpy as np

            frame = cv2.imdecode(np.frombuffer(args.image.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError("Could not decode the source image")
            if args.line_model:
                for name in ("inference.json", "inference.pdiparams", "inference.yml"):
                    if not (args.line_model/name).is_file():
                        raise ValueError("Incomplete local model directory")
                os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
                from paddleocr import TextRecognition
                model = TextRecognition(model_name=args.name, model_dir=str(args.line_model),
                                        device="cpu", cpu_threads=4, enable_mkldnn=True)
            if args.kind:
                result = review_paddle_page(obj, frame, recognizer=model, protected_boxes=protected,
                                            dark=args.dark, **options)
            else:
                result = review_paddle(obj, frame, recognizer=model, protected_boxes=protected,
                                       max_retries=3 if args.max_retries is None else args.max_retries,
                                       retry_weak=args.retry_weak, dark=args.dark)
        sys.stdout.buffer.write((json.dumps(asdict(result), ensure_ascii=False, indent=2)+"\n").encode("utf8"))
    except (OSError, ImportError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    finally:
        if model is not None:
            model.close()


if __name__ == "__main__":
    main()
