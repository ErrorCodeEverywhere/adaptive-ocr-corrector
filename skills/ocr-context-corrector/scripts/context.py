"""Standalone skill entry point for the shared adaptive_ocr engine."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from adaptive_ocr.context import DEFAULT_DB, learn_pairs, main, run

if __name__ == "__main__":
    main()
