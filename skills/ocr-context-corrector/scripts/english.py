"""English review entry point for the standalone Skill."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from adaptive_ocr.english_cli import main
    main()
