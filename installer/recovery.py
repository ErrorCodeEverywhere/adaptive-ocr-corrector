"""One opt-in, local batch checkpoint. No browser-provided paths.

Keep the immutable portable job in bounded chunks. Commit page changes and the
new revision together so a stale tab cannot overwrite a newer checkpoint.
"""
from contextlib import closing, contextmanager, nullcontext
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import time

LIMIT = 512 * 1024**2
MAX_CHANGES = 64 * 1024**2
CHUNK = 1024**2


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def require(condition):
    if not condition:
        raise ValueError("Invalid recovery data / 恢复数据不完整或已损坏")


class Recovery:
    def __init__(self, folder):
        self.path = Path(folder) / "batch-recovery.sqlite3"

    @contextmanager
    def transaction(self, *, create=False, write=False, writer=None):
        if not create and not self.path.is_file():
            raise ValueError("No saved batch / 没有恢复副本")
        try:
            connection=closing(sqlite3.connect(self.path,timeout=5)) if writer is None else nullcontext(writer)
            with connection as db, db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                if create:
                    db.execute("CREATE TABLE IF NOT EXISTS checkpoint (info BLOB, settings BLOB)")
                    db.execute("CREATE TABLE IF NOT EXISTS source (part INTEGER PRIMARY KEY, payload BLOB)")
                    db.execute("CREATE TABLE IF NOT EXISTS changes (position INTEGER PRIMARY KEY, payload BLOB, digest BLOB)")
                yield db
        except sqlite3.Error as exc:
            raise ValueError("Check recovery storage and free space / 请检查恢复文件和可用空间") from exc

    @staticmethod
    def info(db, expected=None):
        row = db.execute("SELECT info FROM checkpoint").fetchone()
        info = json.loads(row[0]) if row else {}
        if expected is not None and info.get("revision", "") != expected:
            raise ValueError("Checkpoint changed. Refresh before retrying / 恢复副本已变化，请刷新后重试")
        return info

    def status(self):
        if not self.path.is_file():
            return {}
        with self.transaction() as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='checkpoint'").fetchone():
                return {}
            return self.info(db)

    @staticmethod
    def clear(db):
        for table in ("checkpoint", "source", "changes"):
            db.execute("DELETE FROM " + table)

    def discard(self, revision):
        require(isinstance(revision, str) and revision)
        with self.transaction(write=True) as db:
            self.info(db, revision)
            self.clear(db)
            db.commit()
            # Release pages occupied by inputs. Never unlink an open database
            # or replace a checkpoint created concurrently in another window.
            db.execute("VACUUM")
        return {}

    def save(self, stream, length, expected):
        require(isinstance(expected, str) and 80 < length <= LIMIT)
        header = stream.read(80)
        require(len(header) == 80 and header[:8] == b"OCRJOB1\n" and header[8:16].isdigit())
        size = int(header[8:16])
        require(0 < size <= min(MAX_CHANGES, length - 80))
        manifest = stream.read(size)
        require(len(manifest) == size and hashlib.sha256(manifest).hexdigest().encode() == header[16:])
        job = json.loads(manifest)
        items = job["items"]
        require(job["kind"] in ("images", "text") and isinstance(items, list) and items)
        total = len(items)
        done = 0
        with self.transaction(create=True, write=True) as db:
            self.info(db, expected)
            self.clear(db)
            db.execute("INSERT INTO source VALUES(0,?)", (header + manifest,))
            left = length - 80 - size
            pending = bytearray()
            def store():
                db.execute("INSERT INTO source(payload) VALUES(?)", (pending,))
                pending.clear()
            for item in items:
                done += item["saved"]["status"] != "pending"
                for key, digest, limit in (("bytes", "hash", (20 if job["kind"]=="images" else 2)*1024**2),
                                           ("answerBytes", "answerHash", 65536)):
                    if key == "answerBytes" and key not in item:
                        continue
                    n = item[key]
                    require(type(n) is int and 0 <= n <= min(left, limit))
                    left -= n
                    check = hashlib.sha256()
                    while n:
                        buf = stream.read(min(n, CHUNK))
                        require(buf)
                        check.update(buf)
                        pending.extend(buf)
                        if len(pending) >= CHUNK:
                            store()
                        n -= len(buf)
                    require(check.hexdigest() == item[digest])
            require(left == 0)
            if pending:
                store()
            info = dict(revision=secrets.token_hex(16), total=total, done=done, changed_bytes=0,
                        modified=int(time.time()), size=length, index=job["index"])
            db.execute("INSERT INTO checkpoint VALUES(?,?)", (encode(info), encode(job["settings"])))
        return info

    def writer(self):
        """A sequential batch can reuse one connection across request threads."""
        if not self.path.is_file():
            raise ValueError("No saved batch / 没有恢复副本")
        try:
            db=sqlite3.connect(self.path,timeout=5,check_same_thread=False)
            try:
                db.execute("PRAGMA synchronous=FULL")
                # Keep SQLite's rollback journal on shares and filesystems
                # where a write-ahead log cannot be shared reliably.
                if not str(self.path).startswith("//") and not str(self.path).startswith("\\\\"):
                    try:
                        db.execute("PRAGMA journal_mode=WAL")
                    except sqlite3.OperationalError:
                        pass
                return db
            except Exception:
                db.close()
                raise
        except sqlite3.Error as exc:
            raise ValueError("Recovery unavailable / 请检查恢复文件和可用空间") from exc

    def update(self, obj, *, writer=None):
        require(isinstance(obj["revision"], str) and obj["revision"])
        with self.transaction(write=True, writer=writer) as db:
            info = self.info(db, obj["revision"])
            total = info["total"]
            require(type(obj["index"]) is int and 0 <= obj["index"] < total)
            require(type(obj["done"]) is int and info["done"] <= obj["done"] <= total)
            require(isinstance(obj["items"], list) and 0 < len(obj["items"]) <= total)
            settings = obj["settings"]
            previous = json.loads(db.execute("SELECT settings FROM checkpoint").fetchone()[0])
            require(isinstance(settings, dict) and (previous is None or previous == settings))
            size = info.get("changed_bytes", 0)
            positions = set()
            for change in obj["items"]:
                pos = change["position"]
                require(type(pos) is int and 0 <= pos < total and pos not in positions)
                positions.add(pos)
                require(change["saved"]["status"] in ("ok", "error"))
                payload = encode(change)
                prior = db.execute("SELECT length(payload)+1 FROM changes WHERE position=?", (pos,)).fetchone()
                size += len(payload) + 1 - (prior[0] if prior else 0)
                db.execute("INSERT OR REPLACE INTO changes VALUES(?,?,?)",
                           (pos, payload, hashlib.sha256(payload).digest()))
            if size > MAX_CHANGES:
                raise ValueError("Recovery changes exceed 64 MiB / 恢复记录超过 64 MiB，请拆分批次")
            info.update(revision=secrets.token_hex(16), modified=int(time.time()), changed_bytes=size,
                        done=obj["done"], index=obj["index"])
            db.execute("UPDATE checkpoint SET info=?, settings=?", (encode(info), encode(settings)))
        return info

    def download(self, revision, begin, write):
        """Stream the original OCRJOB plus checked changes from one read transaction."""
        require(isinstance(revision, str) and revision)
        with self.transaction() as db:
            info = self.info(db, revision)
            settings = json.loads(db.execute("SELECT settings FROM checkpoint").fetchone()[0])
            metadata = encode(dict(info=info, settings=settings)) + b"\n"
            require(db.execute("SELECT sum(length(payload)) FROM source").fetchone()[0] == info["size"])
            size = len(metadata)
            for payload, checksum in db.execute("SELECT payload,digest FROM changes"):
                require(hashlib.sha256(payload).digest() == checksum)
                size += len(payload) + 1
            require(size - len(metadata) == info.get("changed_bytes", 0))
            require(size < 100000000)
            begin(8 + size + info["size"])
            write(f"{size:08d}".encode() + metadata)
            for payload, in db.execute("SELECT payload FROM changes ORDER BY position"):
                write(payload + b"\n")
            for payload, in db.execute("SELECT payload FROM source ORDER BY part"):
                write(payload)
