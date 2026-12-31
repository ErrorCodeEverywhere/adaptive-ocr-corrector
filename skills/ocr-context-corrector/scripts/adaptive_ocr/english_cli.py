"""Review English prose or statically check one Python snippet."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from .english import review_english
from .syntax import review_python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from . import __version__
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("file", help="UTF-8 text or - for stdin")
    parser.add_argument("--python", action="store_true", help="Static Python syntax review")
    parser.add_argument("--model", type=Path, help="Verified local English model directory")
    parser.add_argument("--max-masks", type=int, default=8)
    parser.add_argument("--terms", type=Path, help="Trusted JSON mapping of words to cue lists")
    args = parser.parse_args()
    if args.python and (args.terms or args.model):
        parser.error("Prose options cannot be used with --python")
    try:
        data = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        text = data.decode("utf-8-sig")
        if args.python:
            result = review_python(text)
        else:
            from .masked import MaskedEnglish
            terms = json.loads(args.terms.read_text("utf-8-sig")) if args.terms else None
            predictor = MaskedEnglish(args.model) if args.model else None
            result = review_english(text, terms=terms, predictor=predictor, max_masks=args.max_masks)
        sys.stdout.buffer.write((json.dumps(asdict(result), ensure_ascii=False, indent=2)+"\n").encode("utf8"))
    except (ValueError, ImportError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
