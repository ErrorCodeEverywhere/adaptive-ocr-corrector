"""Build a temporary project vocabulary from selected local resources."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .project import ProjectContext


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",help="UTF-8 OCR text, or - for standard input")
    parser.add_argument("--project",required=True,help="Stable lowercase project key")
    parser.add_argument("--root",type=Path,required=True,help="Trusted project directory")
    parser.add_argument("--source",action="append",help="Relative source path (repeatable)")
    parser.add_argument("--engine",help="Optional engine key")
    parser.add_argument("--language",choices=("auto","zh","mixed","en"),default="auto")
    parser.add_argument("--save-db",type=Path,help="Explicitly replace the project source snapshot in this database")
    args=parser.parse_args()
    try:
        content=(sys.stdin.buffer.read() if args.file=="-" else Path(args.file).read_bytes()).decode("utf-8-sig")
        with ProjectContext(args.project,args.save_db,engine=args.engine) as model:
            profile=model.refresh(args.root,args.source)
            result=model.review(content,language=args.language)
        payload=json.dumps(dict(profile=profile,result=asdict(result)),ensure_ascii=False,indent=2)
        sys.stdout.buffer.write((payload+"\n").encode("utf8"))
    except (OSError,ValueError,UnicodeError) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
