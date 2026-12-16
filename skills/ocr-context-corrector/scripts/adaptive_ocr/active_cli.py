"""Rank suspect OCR words or save one explicitly verified answer."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys

from .project import ProjectContext


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from . import __version__
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("file", nargs="?", help="UTF-8 JSON file or - for stdin")
    parser.add_argument("--project", required=True)
    parser.add_argument("--engine")
    parser.add_argument("--limit", type=int, default=10)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--plan", action="store_true",
                           help="Prioritize conflicts and fill spare slots with other spelling questions")
    selection.add_argument("--conflicts", action="store_true",
                        help="Rank individual English precision-mode conflicts")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--root", type=Path, help="Trusted project directory for an in-memory queue")
    group.add_argument("--db", type=Path, help="Explicit local feedback database")
    parser.add_argument("--source", action="append", help="Relative file under --root")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--confirm", help="ID of a current queue item")
    action.add_argument("--retract", help="ID of a previous active confirmation")
    parser.add_argument("--actual", help="Verified word, even if unchanged")
    parser.add_argument("--verified-by", choices=("user", "image"))
    args = parser.parse_args()
    if args.source and not args.root:
        parser.error("--source requires --root")
    if args.confirm is not None or args.retract is not None:
        if not args.db or not args.engine:
            parser.error("Saving feedback requires --db and --engine")
    if args.confirm is not None:
        if not args.actual or not args.verified_by:
            parser.error("--confirm requires --actual and --verified-by")
    elif args.actual is not None or args.verified_by is not None:
        parser.error("Use --confirm to save a checked answer")
    if args.retract is not None:
        if args.file or not args.retract.startswith("al-") or not args.db.is_file():
            parser.error("Use --retract with an active ID, an existing database and no input file")
    elif not args.file:
        parser.error("Supply a file of OCR records")
    try:
        if args.file:
            content = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
            records = json.loads(content.decode("utf-8-sig"))
            if not isinstance(records, list):
                raise ValueError("Expected an array of records")
        with ProjectContext(args.project, args.db, engine=args.engine) as model:
            if args.root:
                model.refresh(args.root, args.source)
            if args.retract is not None:
                model.retract(args.retract)
                result = {"retracted": args.retract}
            else:
                select = model.rank_conflicts if args.conflicts else model.select_reviews
                if args.plan:
                    select = model.plan_reviews
                items = select(records, limit=args.limit)
                if args.confirm is None:
                    result = [asdict(r) for r in items]
                else:
                    item = next((i for i in items if i.id == args.confirm), None)
                    if item is None:
                        raise ValueError("Item is absent or already answered. Refresh the queue.")
                    result = {"confirmed": model.confirm(item, args.actual, source=args.verified_by)}
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf8"))
    except (OSError, TypeError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
