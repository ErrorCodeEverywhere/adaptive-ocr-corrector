"""Build the unsigned 1.1.0 Windows x64 portable installer from release inputs."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_full import build

VERSION = "1.1.0"
NAME = "Adaptive-OCR-" + VERSION
LIB = "skills/ocr-context-corrector/scripts/adaptive_ocr/"
LICENSE_HASH = "d5cc3f93b16bc0a9e293e4cf3c4d8631cd44aa560b76abc9c6f95bc0b68d663b"


def digest(data):
    return sha256(data).hexdigest()


def terms(files):
    def read(name):
        return files[name].decode("utf8").replace("\r\n", "\n")

    notices = read("WINDOWS-NOTICES.txt")
    runtime = read("runtime/LICENSE.txt")
    if "Additional Conditions for this Windows binary build" not in notices:
        raise ValueError("Missing Windows conditions")
    sections = [notices]
    for title, key in [
        ("PROJECT LICENSE", "LICENSE"), ("PROJECT ASSET NOTICES", "THIRD-PARTY.md"),
        ("PYTHON RUNTIME LICENSE", "runtime/LICENSE.txt"),
        *[(n, LIB + n) for n in ("CMU-LICENSE.txt", "cmudict-package-LICENSE.txt",
                                  "DejaVu-LICENSE.txt", "jieba-LICENSE.txt")],
        ("IMAGE COMPONENT SOURCES", "IMAGE-FILES.txt")
    ]:
        sections.append(title + "\n\n" + read(key))
    if "Microsoft Distributable Code" not in runtime:
        raise ValueError("Missing runtime conditions")
    return ("\n\n".join(sections).rstrip() + "\n").replace("\n", "\r\n").encode("utf8")


def assemble(folder, source, python_zip, wheel):
    raw = folder / "input.zip"
    build(source, python_zip, wheel, raw)
    with zipfile.ZipFile(raw) as z:
        files = {n[len(NAME) + 1:]: z.read(n) for n in z.namelist() if n.startswith(NAME + "/")}
        if len(files) != len(z.namelist()):
            raise ValueError("Duplicate entry or wrong package version")
    allowed = {line[8:] for line in (HERE.parent / "MANIFEST.in").read_text("utf8").splitlines()
               if line.startswith("include ")}
    with zipfile.ZipFile(python_zip) as rt:
        expected = allowed | {"runtime/" + n for n in rt.namelist() if not n.endswith("/")} | {wheel.name}
    if not allowed or set(files) != expected or len(expected) != len({n.casefold() for n in expected}):
        raise ValueError("File inventory differs from the release manifest")
    if any(n.startswith("installer/offline/") or n.lower().endswith((".cer", ".pfx", ".msix"))
           for n in files):
        raise ValueError("Unexpected cache, certificate or package")
    if digest(files["LICENSE"]) != LICENSE_HASH:
        raise ValueError("Unexpected project license")
    for name in ("installer/Setup.cs", "installer/build_setup.py", "installer/build_full.py",
                 "installer/downloads.json", "MANIFEST.in"):
        if files[name].replace(b"\r\n", b"\n") != (HERE.parent / name).read_bytes().replace(b"\r\n", b"\n"):
            raise ValueError("Build the release using matching source files: " + name)
    with zipfile.ZipFile(wheel) as wh:
        lib = {"adaptive_ocr/" + n[len(LIB):] for n in allowed if n.startswith(LIB)}
        info = wheel.name.split("-py3")[0] + ".dist-info/"
        metadata = {info + n for n in ("licenses/LICENSE", "METADATA", "entry_points.txt",
                                       "top_level.txt", "WHEEL", "RECORD")}
        if set(wh.namelist()) != lib | metadata or len(wh.namelist()) != len(lib | metadata):
            raise ValueError("Unexpected wheel contents")
        if wh.read(info + "licenses/LICENSE") != files["LICENSE"]:
            raise ValueError("Wheel license mismatch")
    lock = json.loads(files["installer/downloads.json"])
    for key in ("numpy", "pillow", "opencv-contrib-python"):
        spec = lock["wheels"][key]
        if spec["sha256"].encode() not in files["IMAGE-FILES.txt"]:
            raise ValueError("Image component inventory mismatch")
    (folder / "terms.txt").write_bytes(terms(files))
    files["WINDOWS-FILES.sha256"] = "".join(
        digest(data) + "  " + n + "\n" for n, data in sorted(files.items())).encode()
    payload = folder / "application.zip"
    with zipfile.ZipFile(payload, "x") as z:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo(NAME + "/" + name, (2026, 12, 31, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            mode = zipfile.ZIP_STORED if name.endswith((".whl", ".zip")) else zipfile.ZIP_DEFLATED
            z.writestr(entry, data, compress_type=mode)
    (folder / "application.sha256").write_bytes((digest(payload.read_bytes()) + "\n").encode())
    (folder / "Setup.cs").write_bytes(files["installer/Setup.cs"])


def main():
    parser = ArgumentParser(description=__doc__)
    for flag in ("source", "python-zip", "wheel", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or output.suffix.lower() != ".exe":
        parser.error("Choose a new EXE path")
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp)
        assemble(folder, args.source, args.python_zip, args.wheel)
        built = folder / "Setup.exe"
        subprocess.run([compiler, "/nologo", "/optimize+", "/platform:x64", "/target:winexe",
                        "/codepage:65001", "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                        "/r:System.IO.Compression.dll", "/resource:application.zip,application.zip",
                        "/resource:application.sha256,application.sha256", "/resource:terms.txt,terms",
                        "/out:" + str(built), "Setup.cs"], cwd=folder, check=True)
        built.rename(output)
    print(digest(output.read_bytes()), output.name)


if __name__ == "__main__":
    main()
