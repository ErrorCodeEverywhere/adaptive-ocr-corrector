"""Build one portable Windows app from the same checked sources."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def clean(name):
    parts=PurePosixPath(name).parts
    if (not parts or name.startswith("/") or "\\" in name or ":" in name or
        ".." in parts or any(p in parts for p in (".git", ".venv", "__pycache__", "local-data", "models", "runtime", "validation"))):
        raise ValueError("Unexpected archive path: "+name)
    return parts


def build(source, python_zip, wheel, output, *, image_cache=None):
    lock=json.loads(Path(__file__).with_name("downloads.json").read_bytes())
    if hashlib.sha256(python_zip.read_bytes()).hexdigest()!=lock["python"]["sha256"]:
        raise ValueError("Wrong Python archive")
    prefix="adaptive-ocr-corrector/"
    with zipfile.ZipFile(wheel) as wh, zipfile.ZipFile(source) as src, zipfile.ZipFile(python_zip) as rt:
        if any(z.testzip() for z in (wh,src,rt)):
            raise ValueError("Damaged archive")
        files = {}
        library="skills/ocr-context-corrector/scripts/adaptive_ocr/"
        for entry in src.infolist():
            path=entry.filename
            if entry.is_dir():
                continue
            if not path.startswith(prefix):
                raise ValueError("Expected the project's release source ZIP")
            rel=path[len(prefix):]
            clean(rel)
            if rel.lower().endswith((".sqlite3",".db",".gguf",".dll",".exe",".whl",".pyc",".zip")):
                raise ValueError("Unexpected source file: "+rel)
            if rel == "THIRD-PARTY.md" and src.read(path) != wh.read("adaptive_ocr/THIRD-PARTY.md"):
                raise ValueError("Asset notices differ")
            if rel.startswith(library):
                if src.read(path)!=wh.read("adaptive_ocr/"+rel[len(library):]):
                    raise ValueError("Wheel differs from source: "+rel)
            files[rel]=entry
        for item in ("Install.cmd","installer/wizard.py","installer/discovery.py","installer/reuse.json",
                     "installer/downloads.json","START-HERE.md","LICENSE","THIRD-PARTY.md"):
            if item not in files:
                raise ValueError("Missing "+item)
        if json.loads(src.read(files["installer/downloads.json"]))!=lock:
            raise ValueError("Different installer locks")
        version=src.read(files[library+"__init__.py"]).decode().split('__version__ = "')[1].split('"')[0]
        if wheel.name!=f"adaptive_ocr_corrector-{version}-py3-none-any.whl":
            raise ValueError("Wrong wheel version")
        for filename in ("README.md","README.zh-CN.md"):
            if f"**{version}**" not in src.read(files[filename]).decode()[:500]:
                raise ValueError("The README and library versions must agree.")
        folder=f"Adaptive-OCR-{version}/"
        offline = {}
        if image_cache is not None:
            for key in ("numpy", "pillow", "opencv-contrib-python"):
                spec = lock["wheels"][key]
                archive = image_cache/spec["sha256"]
                if archive.stat().st_size != spec["size"] or hashlib.sha256(archive.read_bytes()).hexdigest() != spec["sha256"]:
                    raise ValueError("Unverified image component: "+key)
                offline[spec["sha256"]] = archive
        for exe in ("python.exe","python313.dll","LICENSE.txt","python313.zip"):
            if exe not in rt.namelist():
                raise ValueError("Incomplete runtime")
        with zipfile.ZipFile(output,"x",zipfile.ZIP_DEFLATED) as out:
            for rel,entry in files.items():
                out.writestr(folder+rel,src.read(entry))
            out.write(wheel,folder+wheel.name)
            for checksum, archive in offline.items():
                out.write(archive,folder+"installer/offline/"+checksum,compress_type=zipfile.ZIP_STORED)
            for entry in rt.infolist():
                if not entry.is_dir():
                    clean(entry.filename)
                    out.writestr(folder+"runtime/"+entry.filename,rt.read(entry))
        with zipfile.ZipFile(output) as result:
            if result.testzip():
                raise ValueError("Corrupted output")
    return output


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image-cache", type=Path, help="Include locked image wheels for offline reuse")
    for name in ("source","python-zip","wheel","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    print(build(**vars(parser.parse_args())))
