"""Check or copy a trusted local Adaptive OCR feedback database."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time


_COLUMNS = {
    "profiles": ("project", "anchors", "terms"),
    "events": ("project", "id", "raw", "proposed", "actual", "source", "cues"),
}


def _check(connection):
    """Check the supported schema and return totals without exposing text or labels."""
    if connection.execute("PRAGMA quick_check").fetchone() != ("ok",):
        raise ValueError("Database failed SQLite quick_check")
    tables = {r[0] for r in connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
    if tables != set(_COLUMNS):
        raise ValueError("Expected an initialized Adaptive OCR feedback database")
    for table, names in _COLUMNS.items():
        columns = connection.execute(f"PRAGMA table_info({table})").fetchall()
        if tuple(x[1] for x in columns) != names:
            raise ValueError("Unsupported feedback schema")
        keys = tuple(x[1] for x in sorted(columns, key=lambda x: x[5]) if x[5])
        if keys != (("project",) if table == "profiles" else ("project", "id")):
            raise ValueError("Unexpected feedback keys")
    if connection.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view')").fetchone():
        raise ValueError("Unexpected database objects")
    scopes = connection.execute("SELECT count(*) FROM profiles").fetchone()[0]
    events, confirmed = connection.execute("SELECT count(*),count(actual) FROM events").fetchone()
    return {"scopes": scopes, "events": events, "confirmed": confirmed, "pending": events-confirmed}


def _readonly(path):
    location = Path(path).expanduser().resolve(strict=True)
    if not location.is_file():
        raise ValueError("Expected an existing database file")
    return sqlite3.connect(location.as_uri()+"?mode=ro", uri=True, timeout=5)


def _unused(path):
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.lexists(str(path) + suffix):
            raise FileExistsError("Use a new destination with no SQLite files or sidecars")


def snapshot(source, destination=None):
    """Copy a consistent SQLite snapshot, publishing only a verified, closed file."""
    with closing(_readonly(source)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        totals = _check(db)
        if destination is None:
            return totals
        path = Path(destination).expanduser()
        _unused(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".adaptive-ocr-", dir=str(path.parent)) as tmp:
            stage = Path(tmp)/"copy.sqlite3"
            stage.touch(mode=0o600, exist_ok=False)
            deadline = time.monotonic() + 30

            def progress(status, remaining, total):
                if status in (5, 6) and time.monotonic() > deadline:
                    raise TimeoutError("Database busy. Close other writers and retry.")

            with closing(sqlite3.connect(stage)) as target:
                db.backup(target, pages=256, progress=progress, sleep=0.1)
                target.execute("PRAGMA journal_mode=DELETE").fetchone()
                if _check(target) != totals:
                    raise ValueError("Backup verification failed")
            with closing(_readonly(stage)) as copied:
                if _check(copied) != totals:
                    raise ValueError("Closed snapshot did not pass verification")
            _unused(path)
            # Windows rename and POSIX link both reject an existing destination.
            if os.name == "nt":
                os.rename(stage, path)
            else:
                os.link(stage, path)
    return totals


def main():
    from . import __version__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    for action in ("check", "backup", "restore"):
        sub = subcommands.add_parser(action)
        sub.add_argument("source", type=Path, help="Existing database or backup")
        if action != "check":
            sub.add_argument("destination", type=Path, help="New private database path")
    args = parser.parse_args()
    try:
        counts = snapshot(args.source, getattr(args, "destination", None))
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(ok=True, action=args.action, **counts), sort_keys=True))


if __name__ == "__main__":
    main()
