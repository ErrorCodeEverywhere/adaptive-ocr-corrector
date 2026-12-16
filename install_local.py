"""Create an isolated environment next to this source checkout, then smoke-test it."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv


def main():
    # Windows may use a legacy encoding when an IDE captures output.
    # Match the child processes even when the checkout path contains CJK text.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", action="store_true",
                        help="Install the image extras as well as the text-only tools.")
    parser.add_argument("--wheel", type=Path,
                        help="Install a supplied local wheel instead of building the checkout.")
    parser.add_argument("--offline", action="store_true",
                        help="Use only a local wheel and optional wheels from the same directory.")
    args = parser.parse_args()
    if sys.version_info < (3,9):
        parser.error("Use Python 3.9 or later")
    if args.offline and not args.wheel:
        parser.error("Specify --wheel with --offline")
    if args.wheel and (not args.wheel.is_file() or args.wheel.suffix != ".whl"
                       or not args.wheel.name.startswith("adaptive_ocr_corrector-")):
        parser.error("Supply the trusted adaptive_ocr_corrector wheel")
    root = Path(__file__).resolve().parent
    folder = root/".venv"
    bindir = folder/("Scripts" if os.name=="nt" else "bin")
    python = bindir/("python.exe" if os.name=="nt" else "python")
    # Never replace an existing directory, follow a redirected environment
    # or update a user's active interpreter on their behalf.
    if folder.exists() or folder.is_symlink():
        parser.error(".venv already exists. Use that environment or a fresh source folder.")
    target = str(args.wheel.resolve()) if args.wheel else "."
    if args.image:
        target += "[image]"
    pip_args = ["--no-index","--find-links",str(args.wheel.resolve().parent)] if args.offline else []
    try:
        venv.EnvBuilder(with_pip=True).create(folder)
        command = [str(python), "-I", "-B", "-X", "utf8"]
        subprocess.run(command+["-m","pip","--isolated","install","--disable-pip-version-check",
                                 *pip_args,target],cwd=root,check=True)
        subprocess.run(command+["-c","from adaptive_ocr import __version__, review_english; "
                                 "print('Adaptive OCR Corrector', __version__); "
                                 "print(review_english('The optional arqument is missing.').text)"],
                       cwd=root,check=True)
        subprocess.run(command+["-m","adaptive_ocr","--self-test"],cwd=root,check=True)
        if args.image:
            subprocess.run(command+["-m","adaptive_ocr.image_cli","--doctor"],cwd=root,check=True)
    except (OSError,subprocess.CalledProcessError) as exc:
        parser.exit(1,f"Installation incomplete. Check {folder} and the error above. {exc}\n")
    print(f"Installed in {folder}")
    print(f"Commands are in {bindir}. Model weights are separate.")


if __name__ == "__main__":
    main()
