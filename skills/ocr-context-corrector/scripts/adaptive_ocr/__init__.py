"""Contextual review of OCR text with optional local feedback."""
from .api import Corrector, Result, TextResult
from .match_fields import match as match_fields
from .context import run

__version__ = "4.2.0"
__all__ = ["Corrector", "Result", "TextResult", "match_fields", "run", "__version__"]
