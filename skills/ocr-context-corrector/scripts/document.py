"""Review a single OCR document, without a project or feedback database."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from adaptive_ocr.document_cli import main
    main()
