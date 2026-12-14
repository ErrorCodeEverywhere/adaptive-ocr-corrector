"""Explicit local engines, lazy cross-checks and conservative English previews."""
from contextlib import ExitStack
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import partial
from typing import Optional
import re
import unicodedata

from .image import OCR, _frame, plan_image
from .safeguards import lexicon, changes_meaning


_LAYOUT = ("paddle", "windows", "tesseract-js")
_VISION = ("glm-ocr", "paddleocr-vl", "qwen3-vl")
_BAD = {"empty-output", "output-truncated", "unexpected-stop", "repeated-output"}
_WORD = re.compile(r"\b[^\W\d_]{3,40}\b")
_CRITICAL = re.compile(
    r"(?:https?://|www\.)\S+|[\w.-]+@[\w.-]+|[^\s]*[/\\_][^\s]*|"
    r"(?:[$£€¥]\s*)?[+-]?\d+(?:[.,:/-]\d+)*%?|\b\w*\d\w*\b|\b[A-Z]{2,}\b"
)


@dataclass(frozen=True)
class RoutedResult:
    """Offsets in edits refer to primary_text. raw always belongs to the first successful reader."""
    raw: str
    text: str
    primary: str
    primary_text: str
    strategy: str
    reason: str
    ink_height: Optional[float]
    calls: tuple
    readings: dict
    edits: tuple
    warnings: tuple
    failures: dict
    review_required: bool


def _key(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def _usable(result):
    return (bool(result.text.strip()) and not _BAD.intersection(result.warnings)
            and getattr(result, "finish_reason", "stop") == "stop")


def _choose(names, strategy, kind, small):
    if strategy not in ("fast", "balanced", "accurate"):
        raise ValueError("Use fast, balanced or accurate")
    if kind not in ("auto", "text", "table", "columns", "code"):
        raise ValueError("Unknown page kind")
    if kind not in ("auto", "text"):
        order = _LAYOUT
    elif strategy == "fast":
        order = ("glm-ocr", "paddle", "windows", "tesseract-js", "paddleocr-vl", "qwen3-vl")
    else:
        # Prefer a paragraph model for tiny text. With no GLM, keep a
        # configured layout pipeline for ordinary English paragraphs.
        order = (("glm-ocr", "paddleocr-vl", "qwen3-vl", "paddle", "tesseract-js", "windows")
                 if small else ("glm-ocr", "paddle", "qwen3-vl", "paddleocr-vl", "tesseract-js", "windows"))
    available = [k for k in order if k in names]
    if not available:
        raise ValueError("This page type needs a configured layout engine")
    return available


def _locked(text, start, end):
    if any(m.start() < end and m.end() > start for m in _CRITICAL.finditer(text)):
        return True
    return ((start and text[start-1] in "/\\_.@#-") or
            (end < len(text) and text[end] in "(@/_-"))


def _confirm(main, peers):
    """Require two independent matching full readings including a layout engine.

    Transfer only an isolated one-letter repair. Never copy a whole paragraph,
    silently replace a known word or accept two variants of the same reader.
    """
    if len(peers)<2 or not set(peers).intersection(_LAYOUT) or len(main)>4096:
        return main, ()
    signatures = {_key(s) for s in peers.values()}
    if len(signatures)!=1 or _key(main) in signatures:
        return main, ()
    other = next((s for k,s in peers.items() if k in _VISION), next(iter(peers.values())))
    if len(other)>4096:
        return main, ()
    words = list(_WORD.finditer(main))
    witness = list(_WORD.finditer(other))
    if len(words)!=len(witness) or len(words)<3:
        return main, ()
    pairs=[(a,b) for a,b in zip(words,witness) if a.group()!=b.group()]
    if len(pairs)!=1:
        return main, ()
    a,b=pairs[0]
    old,new=a.group(),b.group()
    if not all("LATIN" in unicodedata.name(c, "") for c in old+new):
        return main, ()
    ordinary = (old.islower() and new.islower() and old not in lexicon()
                and new in lexicon() and not changes_meaning(old,new))
    # Names and accents need three witnesses including a non-generative
    # reader. No case transitions, token merges or edits between known words.
    name = (len(peers)>=3 and len(old)>=5 and old.istitle() and new.istitle()
            and old.lower() not in lexicon() and len(old)==len(new)
            and all(re.search(r"\b"+re.escape(new)+r"\b",s) for s in peers.values()))
    if (_locked(main,*a.span()) or _locked(other,*b.span()) or
            not (ordinary or name)):
        return main, ()
    if sum(max(j-i,v-u) for op,i,j,u,v in
           SequenceMatcher(None,old,new,autojunk=False).get_opcodes() if op!="equal")!=1:
        return main, ()
    candidate=main[:a.start()]+new+main[a.end():]
    if _key(candidate)!=_key(other):
        return main, ()
    return candidate, (dict(start=a.start(),end=a.end(),raw=old,text=new,
                            support=tuple(peers),reason="confirmed-name" if name else "confirmed-spelling"),)


def _route(names, read, *, strategy, kind, ink_height):
    """The same decision function runs on live engines and frozen first passes."""
    small = ink_height is not None and ink_height <= 9
    order = _choose(names,strategy,kind,small)
    calls,failures,readings,flags = [],{}, {}, []
    def ask(key):
        calls.append(key)
        try:
            value = read(key)
        except (OSError, RuntimeError, ValueError, ImportError) as exc:
            failures[key] = type(exc).__name__
            return False
        readings[key] = value
        if not _usable(value):
            flags.append("unusable-"+key)
            return False
        return True
    primary = next((key for key in order if ask(key)),None)
    if not readings:
        raise RuntimeError("All configured OCR engines failed: "+", ".join(failures))
    if primary is None:
        primary=next(iter(readings))
        flags.append("no-complete-reading")
    result=readings[primary]
    main=result.text
    scores = [line.score for line in result.lines if line.score is not None]
    if scores and min(scores) < .90:
        flags.append("low-line-score")
    text,edits=main,()
    reason="primary-only"
    if primary != order[0]:
        flags.append("fallback-used")
    if kind not in ("auto","text"):
        reason="layout-required"
    elif not _usable(result):
        reason="no-complete-reading"
    elif strategy!="fast":
        if strategy=="accurate":
            reason="verify"
        elif result.review_required or result.warnings:
            reason="reader-warning"
        elif "low-line-score" in flags:
            reason="low-line-score"
        elif small:
            reason="small-text"
        elif _CRITICAL.search(main):
            reason="sensitive-token"
        if reason!="primary-only":
            peers={}
            # For the low-cost check the region reader can often confirm
            # the primary without loading the full PP-OCRv5 pipeline.
            checks = (("paddleocr-vl", "paddle") if strategy == "balanced"
                      else ("paddle", "paddleocr-vl"))
            for k in (*checks, "glm-ocr", "qwen3-vl", "tesseract-js", "windows"):
                if k not in order or k in calls:
                    continue
                if ask(k):
                    peers[k]=readings[k].text
                    if _key(main)==_key(peers[k]) or len(peers)>=3:
                        break
                    if len(peers)==2:
                        if strategy!="accurate" or len({_key(v) for v in peers.values()})>1:
                            break
            if not peers:
                flags.append("no-independent-check")
            elif any(_key(v)!=_key(main) for v in peers.values()):
                text,edits=_confirm(main,peers)
                flags.append(edits[0]["reason"] if edits else "readings-disagree")
            if any(_CRITICAL.findall(v)!=_CRITICAL.findall(main) for v in peers.values()):
                if edits:
                    flags.remove(edits[0]["reason"])
                flags.append("protected-token-disagreement")
                text,edits=main,()
    if failures:
        flags.append("engine-failed")
    warnings=tuple(dict.fromkeys([*result.warnings,*flags]))
    return RoutedResult(next(iter(readings.values())).raw,text,primary,main,strategy,reason,
                        ink_height,tuple(calls),readings,edits,warnings,failures,
                        bool(warnings or result.review_required or edits))


class OCRRouter:
    """Route one local frame at a time. Supplied readers stay caller-owned.

    Factory values must return context managers. They are opened on first use
    and reused until this router closes, including on exceptional exits.
    """
    def __init__(self, readers=None, *, factories=None, strategy="balanced"):
        self._readers=dict(readers or {})
        self._factories=dict(factories or {})
        self._names=set(self._readers)|set(self._factories)
        if (not self._names or self._names-set(_LAYOUT+_VISION)
                or set(self._readers).intersection(self._factories)):
            raise ValueError("Use distinct supported engine names")
        if (not all(callable(getattr(e,"read",None)) for e in self._readers.values())
                or not all(callable(f) for f in self._factories.values())):
            raise ValueError("Supply readers or context manager factories")
        from .vision import LocalVision
        for key, value in self._readers.items():
            if isinstance(getattr(value, "engine", None), LocalVision) and value.engine.engine != key:
                raise ValueError("Reader name differs from the selected vision profile")
        for values in (self._readers,self._factories):
            if len(set(map(id,values.values())))!=len(values):
                raise ValueError("An engine cannot vote twice")
        _choose(self._names,strategy,"auto",False)
        self.strategy=strategy
        self._stack=ExitStack()
        self._closed=False

    def __enter__(self):
        if self._closed:
            raise RuntimeError("Router already closed")
        return self

    def close(self):
        self._closed=True
        self._stack.close()

    def __exit__(self,*exc):
        self.close()

    @classmethod
    def from_local(cls, *, server, model_dir, profiles=None, strategy="balanced",
                   detector=None, reader=None, max_tokens=384):
        """Use only the explicitly supplied local model directory and paths."""
        from pathlib import Path
        from .vision_server import WEIGHTS
        if (detector is None)!=(reader is None):
            raise ValueError("Pair detector and reader for PP-OCRv5")
        if type(max_tokens) is not int or not 1 <= max_tokens <= 8192:
            raise ValueError("Use a token budget from 1 to 8192")
        if profiles is not None and not isinstance(profiles, (tuple, list)):
            raise ValueError("Supply a list of profile names")
        if profiles is None:
            if not model_dir:
                raise ValueError("Provide a local model directory")
            profiles=[k for k,pair in WEIGHTS.items()
                      if all((Path(model_dir)/f).is_file() for f in pair)]
        if profiles and (not server or not model_dir):
            raise ValueError("Supply both server and model_dir for local vision models")
        if len(set(profiles))!=len(profiles) or set(profiles)-set(WEIGHTS):
            raise ValueError("Use distinct supported vision profiles")
        factories={k:partial(OCR.from_gguf,k,server=server,model_dir=model_dir,
                             max_tokens=max_tokens) for k in profiles}
        if detector is not None:
            factories["paddle"]=partial(OCR.from_local,detector,reader)
        return cls(factories=factories,strategy=strategy)

    def read(self, source, *, kind="auto", strategy=None, protected_boxes=()):
        if self._closed:
            raise RuntimeError("Router already closed")
        if tuple(protected_boxes):
            raise ValueError("Redact before routing or select a layout engine with protected boxes")
        import cv2
        frame=_frame(source)
        h,w=frame.shape[:2]
        plan=plan_image(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY).tobytes(),w,h)
        def read_one(key):
            if key not in self._readers:
                reader=self._stack.enter_context(self._factories[key]())
                if any(reader is obj for obj in self._readers.values()):
                    raise ValueError("Duplicate OCR instance")
                self._readers[key]=reader
            return self._readers[key].read(frame,kind=kind)
        return _route(self._names, read_one, strategy=self.strategy if strategy is None else strategy,
                      kind=kind, ink_height=plan.ink_height)
