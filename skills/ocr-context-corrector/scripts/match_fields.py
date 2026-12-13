"""Standalone skill entry point for exact and visual catalog matching."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from adaptive_ocr.match_fields import main, match

if __name__ == "__main__":
    main()
