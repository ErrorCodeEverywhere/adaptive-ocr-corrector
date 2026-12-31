"""Acquire the three pinned image wheels without invoking any OCR engine."""
from pathlib import Path
import argparse
import shutil
import sys
import tempfile
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from assets import BASE, LOCK, matches, transfer

FILES = [(name, LOCK["wheels"][name]) for name in BASE]


def stage(directory=None, fetch=False, destination=HERE / "offline"):
    """Commit a verified set as one directory. Preserve partial and existing data."""
    if fetch == (directory is not None):
        raise ValueError("Choose either the official downloads or a local folder.")
    if destination.exists() or destination.is_symlink():
        if not destination.is_symlink() and not destination.is_junction() and all(
                matches(destination / spec["sha256"], spec) for _, spec in FILES):
            print("All three image components are already verified.")
            return
        raise ValueError("The existing image set is incomplete or damaged. Install to a fresh folder.")
    if shutil.disk_usage(destination.parent).free < sum(x["size"] for _, x in FILES) + 16*1024**2:
        raise ValueError("Make at least 85 MB of free space available.")
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".image-") as tmp:
        target = Path(tmp) / "offline"
        target.mkdir()
        for index, (name, spec) in enumerate(FILES, 1):
            parsed = urlsplit(spec["url"])
            if parsed.scheme != "https" or parsed.hostname != "files.pythonhosted.org":
                raise ValueError("Unexpected package source.")
            filename = parsed.path.rsplit("/", 1)[1]
            print(f"{index}/3  {filename}", flush=True)
            output = target / spec["sha256"]
            if fetch:
                transfer(spec, output, lambda *_: None, lambda: False)
            else:
                source = next((directory / n for n in (filename, spec["sha256"])
                               if matches(directory / n, spec)), None)
                if source is None:
                    raise ValueError("Missing file or incorrect checksum: " + filename)
                shutil.copyfile(source, output)
            if not matches(output, spec):
                raise ValueError("Image component verification failed: " + name)
        target.rename(destination)
    print("Image components verified. Open Install.cmd to start the app.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--download", action="store_true")
    group.add_argument("--import-dir", type=Path)
    args = parser.parse_args()
    if not args.download and args.import_dir is None:
        print("Adaptive OCR | Windows image tools")
        print("Close the app before setup. NumPy, Pillow and OpenCV use their own terms.")
        print("See WINDOWS-NOTICES.txt and IMAGE-FILES.txt before proceeding.")
        print("1   Download 65.44 MB from files.pythonhosted.org (PyPI)")
        print("2   Import all three wheel files from a local folder without network access")
        choice = input("Choose 1 or 2, or press Enter to cancel: ").strip()
        if choice == "1":
            args.download = True
        elif choice == "2":
            folder = input("Paste the folder path: ").strip().strip('"')
            if not folder:
                return 0
            args.import_dir = Path(folder)
        else:
            return 0
    stage(args.import_dir, args.download)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, EOFError) as exc:
        print("Image setup stopped. " + str(exc), file=sys.stderr)
        sys.exit(1)

