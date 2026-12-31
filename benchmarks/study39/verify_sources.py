"""Stage local files only. Never download or execute a model or a checkout here."""
from pathlib import Path
import json, hashlib, sys, shutil

root = Path(__file__).resolve().parent
if len(sys.argv) != 3 or not __debug__:
    raise SystemExit("Run with trusted 0.37 and 0.38 checkout paths, without -O")


def snapshot(data, expected, label):
    # Files in the Windows snapshot may have one trailing CRLF.
    lf = data.replace(b"\r\n", b"\n")
    for form in (data, lf, lf.rstrip(b"\n") + b"\r\n", lf[:-1] + b"\r\n"):
        if hashlib.sha256(form).hexdigest() == expected:
            return form
    raise ValueError("Different file: " + label)


manifest = json.loads((root/"expected.json").read_bytes())
protocol = root/"protocol.md"
protocol.write_bytes(snapshot(protocol.read_bytes(), manifest["protocol"], "protocol.md"))
sources = json.loads((root/"sources.json").read_bytes())
if (root/"pred").exists() or (root/"lock.json").exists():
    raise SystemExit("Use a clean working copy of study39")
for name, record in sources.items():
    if Path(name).name != name:
        raise ValueError("Expected a file name")
    f = root/"source"/name
    if hashlib.sha256(f.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError("Source differs from the original snapshot: "+name)
    (root/"source"/(name+".url")).write_bytes(record["url"].encode())
if set(f.name for f in (root/"source").glob("*.pdf")) != {s for s in sources if s.endswith(".pdf")}:
    raise ValueError("Unexpected PDF input")
for key, folder, dest in (("prior",sys.argv[1],"baseline"), ("current",sys.argv[2],"subject/scripts/adaptive_ocr")):
    skill = Path(folder)/"skills/ocr-context-corrector"
    lib = skill/"scripts/adaptive_ocr"
    target = root/dest
    target.mkdir(parents=True,exist_ok=False)
    for name, expected in manifest[key].items():
        if Path(name).name != name or not name.endswith(".py"):
            raise ValueError("Unexpected file name")
        data = (lib/name).read_bytes().replace(b"\r\n",b"\n")
        data = snapshot(data, expected, name)
        (target/name).write_bytes(data)
    # Static dictionaries used by the readers are included in the historical source tree.
    for f in list(lib.glob("*.json")) + list(lib.glob("*.txt")):
        shutil.copyfile(f,target/f.name)
references = root/"subject/references"
references.mkdir(exist_ok=True)
shutil.copyfile(skill/"references/vision-models.json",references/"vision-models.json")
(root/"images").mkdir(exist_ok=True)
print("Sources checked. No OCR has been run.")
