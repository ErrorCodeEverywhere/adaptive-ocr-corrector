"""Project review entry point for an installed Agent Skill."""
from pathlib import Path
import sys

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from adaptive_ocr.project_cli import main
    main()
