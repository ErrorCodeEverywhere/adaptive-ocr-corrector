"""Prioritize English page checks without changing OCR or its review policy."""
from dataclasses import dataclass
import re

from .mixed_page import MixedPage
from .safeguards import lexicon


@dataclass(frozen=True)
class PageReview:
    """A zero-based input index and sorting signals, not a confidence estimate."""
    index: int
    points: int
    reasons: tuple
    review_required: bool
    warnings: tuple


def _entry(index, page):
    if not isinstance(page, MixedPage):
        raise TypeError("Expected a MixedPage from read_page")
    text = page.text
    signals = {}
    if not text.strip() or any(region.error for region in page.regions):
        signals["empty-or-failed"] = 100
    if page.review_required:
        signals["reader-review"] = 1
    flags = set(page.warnings)
    for region in page.regions:
        if region.result is not None:
            flags.update(region.result.warnings)
    if flags.intersection({"output-truncated", "unexpected-stop", "no-complete-reading",
                           "region-failed", "whole-incomplete"}):
        signals["incomplete"] = 50
    if flags.intersection({"sign", "unit-case", "disagreement", "check-numeric-lookalike",
                           "check-numeric-dash", "check-underscore", "check-word-coverage",
                           "check-line-fragment", "check-lookalike", "check-quote-pair"}):
        signals["content-warning"] = 12
    if any(flag.endswith("-preview") for flag in flags) or page.raw != text:
        signals["compare-preview"] = 5
    if re.search(r"[\ufffd\u25a1]|[A-Za-z][•·][A-Za-z]", text):
        signals["broken-glyph"] = 12
    if re.search(r"[A-Za-z]\d[A-Za-z]|[a-z][A-Z][a-z]", text):
        signals["mixed-token"] = 3
    if re.search(r"[{}=_<>]|[a-zA-Z]\(|\d[.,]\d", text):
        signals["literal-or-value"] = 3

    # Unfamiliar words are weak evidence. Cap their effect so a list of
    # names cannot outrank missing text or an interrupted read.
    words = re.findall(r"\b[A-Za-z]{3,40}\b", text)
    if words:
        known = lexicon()
        misses = sum(word.islower() and word not in known for word in words)
        if misses:
            signals["unfamiliar-spelling"] = min(10, 2*misses)
    return PageReview(index, sum(signals.values()), tuple(signals),
                      page.review_required, page.warnings)


def rank_pages(pages):
    """Return compact review entries in descending priority, stable on ties.

    Accepts an iterable of MixedPage results. No OCR calls, edits, learning,
    path lookups or changes to review_required are made. Every page is kept.
    """
    entries = (_entry(i, page) for i, page in enumerate(pages))
    return sorted(entries, key=lambda row: -row.points)
