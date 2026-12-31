"""Run an opt-in Windows OCR soak test on a folder of local PNG images.

Run with the Python runtime from an extracted Windows version. No input text,
pictures, file names, or credentials go into the report. This is a repeated
output check. Use the separate paired benchmark for accuracy against references.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]


def fingerprint(row):
    return sha256(json.dumps([row[k] for k in ("raw","reading","preview","warnings",
                                              "review_required","engines")],
                             ensure_ascii=True).encode("ascii")).digest()


def exercise(session, files, *, passes, seconds, report, pages=0, idle=0):
    """Exercise a single long-lived batch. A clean image must follow each bad one."""
    token=session.route("batch/open",dict(kind="images",engine="windows"))["token"]
    def read(data):
        return session.route("batch/item",dict(token=token,data=data,extension=".png"))
    expected={}
    start=time.monotonic()
    iteration=total=errors=drift=bad=0
    first_worker=None
    try:
        while iteration<passes or total<pages or time.monotonic()-start<seconds:
            iteration+=1
            indices=list(range(len(files)))
            random.Random(173681+iteration).shuffle(indices)
            timings=[]
            for index in indices:
                data=files[index].read_bytes()
                identity=sha256(data).digest()
                before=time.monotonic()
                row=read(data)
                timings.append((time.monotonic()-before)*1000)
                total+=1
                if row["status"]!="ok":
                    errors+=1
                    continue
                proc=session.batch.proc
                if first_worker is None:
                    first_worker=proc
                if proc is not first_worker:
                    raise RuntimeError("Worker restarted unexpectedly")
                evidence=(identity,fingerprint(row))
                if expected.setdefault(index,evidence)!=evidence:
                    drift+=1
            if read(b"invalid-image")["status"]!="error":
                raise RuntimeError("Malformed image accepted")
            bad+=1
            entry=dict(round=iteration,pages=total,failures=errors,changes=drift,
                       invalid_rejected=bad,elapsed_s=round(time.monotonic()-start,2),
                       median_ms=round(statistics.median(timings),2))
            print(json.dumps(entry),file=report,flush=True)
            print(json.dumps(entry),flush=True)
            if errors or drift:
                raise RuntimeError("One or more pages failed or changed")
        data=files[0].read_bytes()
        check=read(data)
        if (check["status"]!="ok" or (sha256(data).digest(),fingerprint(check))!=expected.get(0)
                or errors or drift or session.batch.proc is not first_worker):
            raise RuntimeError("One or more pages failed or changed")
        if idle:
            time.sleep(idle)
    finally:
        session.route("batch/end",dict(token=token))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("report",type=Path)
    parser.add_argument("--passes",type=int,default=2)
    parser.add_argument("--minutes",type=int,default=0)
    parser.add_argument("--pages",type=int,default=0,help="Minimum valid reads, rounded up to full passes")
    parser.add_argument("--idle",type=int,default=0,help="Seconds to leave the worker idle before closing")
    args=parser.parse_args()
    if args.passes<1 or min(args.minutes,args.pages,args.idle)<0:
        parser.error("Choose positive passes and nonnegative minutes, pages and idle time")
    if sys.platform!="win32" or sys.version_info[:2]!=(3,13):
        parser.error("Use the extracted Windows package runtime")
    sys.path.insert(0,str(ROOT/"installer"))
    from wizard import Session
    from adaptive_ocr.batch import _files, IMAGE_BYTES
    files=sorted(args.folder/p for p in _files(args.folder) if p.lower().endswith(".png"))
    if not files or any(p.stat().st_size>IMAGE_BYTES for p in files):
        parser.error("Select nonempty test data with PNG images up to 20 MiB each")
    with tempfile.TemporaryDirectory() as tmp, args.report.open("x",encoding="utf8") as output:
        session=Session(Path(tmp),discover=False)
        install=session.install
        install.sources["windows"]=dict(kind="system",path="Windows OCR")
        install.save_settings("fixed",["windows"],False)
        if install.estimate(["windows"]):
            parser.error("Expected an offline Windows package")
        install.install("windows")
        exercise(session,files,passes=args.passes,seconds=args.minutes*60,report=output,
                 pages=args.pages,idle=args.idle)


if __name__=="__main__":
    main()
