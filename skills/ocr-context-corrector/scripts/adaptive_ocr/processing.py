"""Local, reversible choice of image processing for one project and reader."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sqlite3
from uuid import uuid4

from .evaluation import evaluate_stages
from .pipeline import Pipeline, PreparedImage, _pipeline_frame
from .router import OCRRouter


@dataclass(frozen=True)
class ProcessingChoice:
    method: str
    reason: str
    examples: int = 0
    wins: int = 0
    saved_errors: int = 0


def image_profile(source):
    """Group ordinary text before recognition. Never use OCR output to select a method."""
    import cv2
    from .adaptive import _classify, _dark_background
    from .mixed_page import _parts
    frame = _pipeline_frame(source)
    kind, height, _ = _classify(frame, "auto")
    if kind != "text" or not height or max(frame.shape[:2]) > 4096:
        return None
    if _dark_background(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)):
        return None
    signals = set()
    boxes, _ = _parts(frame, 16, signals=signals, check_nested_gutters=True)
    if signals or len(boxes) != 1:
        return None
    return ("1-9" if height <= 9 else "10-12" if height <= 12 else
            "13-18" if height <= 18 else "19+")


def sample_id(source):
    """Identify identical decoded pixels, including images saved with different metadata."""
    frame = _pipeline_frame(source)
    digest = sha256(str(frame.shape).encode("ascii"))
    digest.update(frame)
    return digest.hexdigest()


def _choose(rows):
    n = len(rows)
    if n < 3:
        return ProcessingChoice("default", "insufficient", n)
    eligible = []
    for method in ("prepared", "direct"):
        gains = [r["baseline"] - r[method] for r in rows]
        wins = sum(x > 0 for x in gains)
        saved = sum(gains)
        if wins >= 3 and min(gains) >= 0 and 200 * saved >= sum(r["chars"] for r in rows):
            eligible.append(ProcessingChoice(method, "confirmed", n, wins, saved))
    if not eligible:
        return ProcessingChoice("default", "no-consensus", n)
    if len(eligible) == 2 and eligible[0].saved_errors == eligible[1].saved_errors:
        return ProcessingChoice("default", "tie", n)
    return max(eligible, key=lambda c: c.saved_errors)


class ProcessingHistory:
    """A separate local database. No file is created by inspecting or reading images."""

    def __init__(self, path, *, project, reader, mode="windows"):
        if not all(isinstance(v, str) and v.strip() and len(v) <= 128 for v in (project, reader)):
            raise ValueError("Specify a project and a stable reader configuration name")
        if mode not in ("windows", "enlarge", "pad"):
            raise ValueError("Choose a fixed preparation mode")
        self.path = Path(path)
        self.mode = mode
        self.scope = (project, reader, mode)

    @contextmanager
    def _db(self, write=False):
        if not write and not self.path.exists():
            yield None
            return
        if write:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        uri = self.path.resolve().as_uri() + ("?mode=rwc" if write else "?mode=ro")
        with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
            db.row_factory = sqlite3.Row
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("""CREATE TABLE IF NOT EXISTS trials(
                        project TEXT, reader TEXT, mode TEXT, id TEXT PRIMARY KEY,
                        fingerprint TEXT, profile TEXT, chars INTEGER, baseline INTEGER,
                        direct INTEGER, prepared INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(project,reader,mode,fingerprint))""")
                    db.execute("""CREATE TABLE IF NOT EXISTS paused(
                        project TEXT, reader TEXT, mode TEXT, PRIMARY KEY(project,reader,mode))""")
                yield db

    def snapshot(self):
        with self._db() as db:
            if db is None:
                return {"paused": False, "records": []}
            db.execute("BEGIN")
            paused = db.execute("SELECT 1 FROM paused WHERE project=? AND reader=? AND mode=?",
                                self.scope).fetchone()
            rows = db.execute("""SELECT id,profile,chars,baseline,direct,prepared,created FROM trials
                               WHERE project=? AND reader=? AND mode=? ORDER BY rowid DESC""", self.scope)
            return {"paused": bool(paused), "records": [dict(row) for row in rows]}

    def choose(self, source):
        if not self.path.exists():
            return ProcessingChoice("default", "insufficient")
        try:
            with self._db() as db:
                db.execute("BEGIN")
                if db.execute("SELECT 1 FROM paused WHERE project=? AND reader=? AND mode=?",
                              self.scope).fetchone():
                    return ProcessingChoice("default", "paused")
                profile = image_profile(source)
                if not profile:
                    return ProcessingChoice("default", "unsupported")
                rows = db.execute("""SELECT baseline,direct,prepared,chars FROM trials
                                   WHERE project=? AND reader=? AND mode=? AND profile=?""",
                                  self.scope + (profile,)).fetchall()
                return _choose(rows)
        except (sqlite3.Error, OSError, TypeError):
            return ProcessingChoice("default", "unavailable")

    def confirm(self, source, *, baseline, direct, prepared, reference):
        """Explicitly accept one checked comparison. Never store the text or image."""
        frame = _pipeline_frame(source)
        return self._record(image_profile(frame), sample_id(frame), baseline, direct, prepared, reference)

    def _record(self, profile, fingerprint, baseline, direct, prepared, reference):
        if not profile:
            raise ValueError("Use a single block of text / 仅支持单块正文")
        report = evaluate_stages(dict(baseline=baseline, direct=direct, prepared=prepared), reference)
        if not report.reference_chars or report.reference_chars < 20:
            raise ValueError("Verify at least 20 non-space characters / 请核对至少 20 个非空白字符")
        key = uuid4().hex
        with self._db(True) as db:
            if db.execute("SELECT 1 FROM paused WHERE project=? AND reader=? AND mode=?",
                          self.scope).fetchone():
                raise ValueError("Learning paused / 已暂停处理方式学习")
            cursor = db.execute("""INSERT INTO trials
                (project,reader,mode,id,fingerprint,profile,chars,baseline,direct,prepared)
                VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(project,reader,mode,fingerprint) DO NOTHING""",
                (*self.scope,key,fingerprint,profile,report.reference_chars,
                 *(s.errors for s in report.stages)))
            if not cursor.rowcount:
                raise ValueError("Already recorded. Undo it first. / 这张图已记录，请先撤回原记录")
        return key

    def retract(self, key):
        with self._db(True) as db:
            if not db.execute("DELETE FROM trials WHERE project=? AND reader=? AND mode=? AND id=?",
                              (*self.scope,key)).rowcount:
                raise ValueError("Record not found / 找不到这条记录")

    def pause(self, value=True):
        if type(value) is not bool:
            raise TypeError("Expected a boolean")
        with self._db(True) as db:
            if value:
                db.execute("INSERT OR IGNORE INTO paused VALUES (?,?,?)", self.scope)
            else:
                db.execute("DELETE FROM paused WHERE project=? AND reader=? AND mode=?", self.scope)

    def run(self, pipeline, source, **options):
        """Use the same caller-owned reader once. Return the normal result and the decision."""
        from copy import copy
        if (not isinstance(pipeline, Pipeline) or isinstance(pipeline.engine, OCRRouter)
                or pipeline.preprocessing != "auto" or isinstance(source, PreparedImage)):
            raise ValueError("Use one auto-mode reader and an original image")
        frame = _pipeline_frame(source)
        choice = self.choose(frame)
        selected = copy(pipeline)
        if choice.method != "default":
            selected.preprocessing = self.mode if choice.method == "prepared" else "direct"
        return selected.run(frame, **options), choice
