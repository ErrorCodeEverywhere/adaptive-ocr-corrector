"""Cross-check one region from existing engine outputs. No network access."""
from dataclasses import asdict
import json
import argparse
import sys
from pathlib import Path

from .joint import review_joint
from .routing import EngineText


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    from . import __version__
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("file",help="UTF-8 JSON object mapping engine names to text, or -")
    parser.add_argument("--primary",required=True)
    parser.add_argument("--language",choices=("auto","en","zh","mixed"),default="auto")
    args=parser.parse_args()
    try:
        raw=sys.stdin.buffer.read() if args.file=="-" else Path(args.file).read_bytes()
        values=json.loads(raw.decode("utf-8-sig"))
        if not isinstance(values,dict):
            raise ValueError("Expected an object of named readings")
        readings={name:EngineText(**val) if isinstance(val,dict) else EngineText(val)
                  for name,val in values.items()}
        report=review_joint(readings, primary=args.primary, language=args.language)
        payload=json.dumps(asdict(report),ensure_ascii=False,indent=2)
        sys.stdout.buffer.write((payload+"\n").encode("utf8"))
    except (OSError,TypeError,ValueError) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
