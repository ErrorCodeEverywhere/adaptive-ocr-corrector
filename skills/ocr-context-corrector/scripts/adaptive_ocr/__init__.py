"""Contextual review of OCR text with optional local feedback."""
from .api import Corrector, Result, TextResult
from .document import review_document, DocumentResult
from .match_fields import match as match_fields
from .engine import tesseract_confidence
from .context import run
from .semantic import LocalE5

__version__ = "0.10.0"
__all__ = ["review_document", "DocumentResult", "tesseract_confidence", "LocalE5", "Corrector", "Result", "TextResult", "match_fields", "run", "__version__"]
