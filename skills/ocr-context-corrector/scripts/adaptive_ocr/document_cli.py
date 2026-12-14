"""Standalone local review, one document per process."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .document import review_document
from .masked import MaskedEnglish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="UTF-8 text, or - for standard input")
    parser.add_argument("--blocks", action="store_true", help="Read a JSON array of token blocks")
    parser.add_argument("--no-document", action="store_true", help="Compare without document evidence")
    parser.add_argument("--model", type=Path, help="Optional local English mask model directory")
    args = parser.parse_args()
    try:
        payload = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        content = payload.decode("utf-8-sig")
        if args.blocks:
            content = json.loads(content)
            if not isinstance(content, list):
                raise ValueError("Expected a JSON array of token blocks")
        predictor = MaskedEnglish(args.model) if args.model else None
        report = review_document(content, use_document=not args.no_document, predictor=predictor)
        report_json = json.dumps(asdict(report), ensure_ascii=False, indent=2)
        sys.stdout.buffer.write((report_json + "\n").encode("utf8"))
    except (ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
