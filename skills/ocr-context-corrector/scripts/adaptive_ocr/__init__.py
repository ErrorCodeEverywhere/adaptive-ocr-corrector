"""Contextual review of OCR text with optional local feedback."""
from .api import Corrector, Result, TextResult
from .match_fields import match as match_fields
from .context import run
from .semantic import LocalE5

__version__ = "0.8.0"
__all__ = ["LocalE5", "Corrector", "Result", "TextResult", "match_fields", "run", "__version__"]
