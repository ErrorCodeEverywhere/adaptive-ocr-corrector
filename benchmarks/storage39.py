"""Small offline migration exercise. Only use an intentionally prepared historical checkout."""
import argparse
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
DIR = Path("skills/ocr-context-corrector/scripts")


def action(folder, path, step):
    sys.path.insert(0, str(folder / DIR))
    from adaptive_ocr import Corrector, __version__
    with Corrector("project-one", path) as c:
        if step == "seed":
            c.correct("MISQ", occurrence_id="receipt-001")
            c.correct("CEN", occurrence_id="receipt-002")
            c.learn("MISQ", "MISO", cues=["soybean"], source="user", occurrence_id="receipt-001")
            c.learn("CEN", "CELL", cues=["microscope"], source="user", occurrence_id="receipt-002")
        assert c.inspect()["confirmed"] == 2
        assert c.correct("MISQ", context="soybean").text == "MISO"
        assert c.correct("CEN", context="microscope").text == "CELL"
        if step == "retract":
            c.retract("receipt-001")
            assert c.inspect()["confirmed"] == 1
            assert c.correct("MISQ", context="soybean").text == "MISQ"
            assert c.correct("CEN", context="microscope").text == "CELL"
    with Corrector("project-two", path) as other:
        assert other.inspect()["confirmed"] == 0
        assert other.correct("MISQ", context="soybean").text == "MISQ"
        try:
            other.retract("receipt-002")
        except ValueError:
            pass
        else:
            raise AssertionError("Cross-project retraction was accepted")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    print(__version__, step, "ok", flush=True)


def copy_database(source, target):
    with closing(sqlite3.connect(source)) as before, closing(sqlite3.connect(target)) as after:
        before.backup(after)


def exercise(old):
    if not (old / DIR / "adaptive_ocr/__init__.py").is_file():
        raise ValueError("Pass the root of a trusted extracted checkout")
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "trial.db"
        backup = Path(d) / "snapshot.db"
        restored = Path(d) / "restored.db"

        def run(root, location, step):
            subprocess.run([sys.executable, "-I", "-B", __file__, "--child", str(root),
                            str(location), step], check=True)

        run(old, db, "seed")
        copy_database(db, backup)
        run(ROOT, db, "read")
        run(ROOT, db, "retract")
        copy_database(backup, restored)
        run(ROOT, restored, "restored")
        run(old, restored, "reopen")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without optimization flags")
    if len(sys.argv) == 5 and sys.argv[1] == "--child":
        action(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("checkout", type=Path)
        exercise(parser.parse_args().checkout.resolve())
