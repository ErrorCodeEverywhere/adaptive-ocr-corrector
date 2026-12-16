"""Standalone Skill entry point for local database checks and snapshots."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from adaptive_ocr.database import main
    main()
