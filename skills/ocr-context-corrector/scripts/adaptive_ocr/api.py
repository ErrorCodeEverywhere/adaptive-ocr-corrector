"""Application API. A Corrector owns one SQLite connection and one project."""
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from typing import Iterable, Optional, Union
from uuid import uuid4

from .context import process, slug


@dataclass(frozen=True)
class Result:
    """One raw observation and its proposed reading. Always check status."""

    raw: str
    text: str
    status: str
    candidates: tuple
    basis: Optional[str] = None
    occurrence_id: Optional[str] = None
    confidence: Optional[str] = None
    ocr_evidence: Optional[dict] = None


@dataclass(frozen=True)
class TextResult:
    """Proposed text and auditable edits, with offsets into the original string."""

    raw: str
    text: str
    edits: tuple


def _strings(values, label):
    if isinstance(values, (str, bytes)):
        raise ValueError(f"{label} must be an iterable of strings, not a single string")
    return list(values)


class Corrector:
    """Use as a context manager. Omit db_path for a private in-memory database."""

    def __init__(self, project: str, db_path: Optional[Union[str, Path]] = None, *, semantic=None,
                 adaptive: bool = True, engine: Optional[str] = None, closed_catalog: bool = False):
        self._project = slug(project)
        self._engine = slug(engine) if engine is not None else None
        if type(adaptive) is not bool:
            raise ValueError("adaptive must be boolean")
        if type(closed_catalog) is not bool:
            raise ValueError("closed_catalog must be boolean")
        self._closed_catalog = closed_catalog
        self._adaptive = adaptive
        self._semantic = semantic
        path = ":memory:"
        if db_path is not None and str(db_path) != ":memory:":
            location = Path(db_path).expanduser()
            location.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = str(location)
        self._db = sqlite3.connect(path)
        self._cache = {}

    @property
    def project(self) -> str:
        return self._project

    @property
    def engine(self) -> Optional[str]:
        return self._engine

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self) -> None:
        self._cache.clear()
        self._db.close()

    def _request(self, data, *, save=False, inspect=False, allow_new=False, confirm_only=False):
        # data_version tracks other connections. Invalidate our own changes
        # eagerly, including when a write is later rolled back.
        if save and not data.keys() <= {"fields", "titles"}:
            self._cache.clear()
        with self._db:
            return process(self._db, data, self._project, save, inspect,
                           allow_new=allow_new, confirm_only=confirm_only, cache=self._cache,
                           semantic=self._semantic, adaptive=self._adaptive, engine=self._engine,
                            closed_catalog=self._closed_catalog)

    def add_term(self, word: str, *, context: Iterable[str], variants: Iterable[str] = (),
                 exclude: Iterable[str] = (), aliases: Iterable[str] = ()) -> None:
        """Replace the project definition of a single word."""
        entry = {"cues": _strings(context, "context"), "variants": _strings(variants, "variants"),
                 "exclude": _strings(exclude, "exclude"), "aliases": _strings(aliases, "aliases")}
        self._request({"terms": {word: entry}}, save=True)

    def correct(self, raw: str, *, context: str = "", protected: bool = False,
                titles: Optional[Iterable[str]] = None,
                occurrence_id: Optional[str] = None, ocr_confidence: Optional[float] = None,
                char_confidences: Optional[Iterable[Optional[float]]] = None) -> Result:
        """Review without saving. Supply occurrence_id to record a pending observation."""
        field = {"raw": raw, "context": context, "protected": protected}
        if ocr_confidence is not None:
            field["ocr_confidence"] = ocr_confidence
        if char_confidences is not None:
            if isinstance(char_confidences, (str, bytes, bytearray, dict, set, frozenset)):
                raise ValueError("Character confidences must be an ordered sequence of numbers")
            field["char_confidences"] = list(char_confidences)
        if occurrence_id is not None:
            field["id"] = occurrence_id
        return self.correct_many([field], titles=titles, record=occurrence_id is not None)[0]

    def correct_many(self, fields: Iterable[dict], *, titles: Optional[Iterable[str]] = None,
                     record: bool = False) -> list[Result]:
        """Review a batch in order. Recording requires distinct, stable field IDs."""
        if type(record) is not bool:
            raise ValueError("record must be boolean")
        batch = []
        for i, field in enumerate(fields):
            if not isinstance(field, dict):
                raise ValueError("Each field must be a dictionary")
            if record and "id" not in field:
                raise ValueError("Recording requires an explicit id for each field")
            batch.append({"id": f"row-{i}", **field})
        data = {"fields": batch}
        if titles is not None:
            data["titles"] = _strings(titles, "titles")
        rows = self._request(data, save=record)["fields"]
        return [Result(row["raw"], row["value"], row["status"], tuple(row["candidates"]),
                       row.get("basis"), row["id"] if record and row["status"] != "protected" else None,
                       row.get("confidence"), row.get("ocr_evidence")) for row in rows]

    def correct_text(self, text: str, *, phrases: Iterable[str] = (),
                     protected_spans: Iterable[tuple] = (), min_confidence: str = "medium",
                     ocr_tokens: Iterable[dict] = ()) -> TextResult:
        """Review one block of prose. Pass half-open character offsets for protected regions."""
        data = {"text": text, "phrases": _strings(phrases, "phrases"),
                "protected_spans": list(protected_spans), "min_confidence": min_confidence,
                "ocr_tokens": list(ocr_tokens)}
        report = self._request(data)["passage"]
        return TextResult(report["raw"], report["text"], tuple(report["edits"]))

    def learn(self, raw: str, correct: str, *, cues: Iterable[str], source: str,
              occurrence_id: Optional[str] = None) -> str:
        """Record verified feedback. Reuse the returned ID to revise this observation."""
        key = uuid4().hex if occurrence_id is None else slug(occurrence_id)
        label = {"id": key, "raw": raw, "actual": correct, "source": source,
                 "cues": _strings(cues, "cues")}
        self._request({"feedback": [label]}, save=True, allow_new=occurrence_id is None)
        return key

    def retract(self, occurrence_id: str) -> None:
        """Withdraw one label. The original observation remains pending."""
        self._request({"retract": [occurrence_id]}, save=True)

    def inspect(self) -> dict:
        """Return this project's vocabulary and feedback. May include private text."""
        return self._request({}, inspect=True)
