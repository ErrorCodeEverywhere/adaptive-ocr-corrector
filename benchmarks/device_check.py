"""Offline Windows OCR smoke test for an extracted Windows package.

Run with runtime/python.exe -I -B -X utf8 benchmarks/device_check.py report.json
in the extracted directory. Uses only bundled examples and temporary settings.
The output is a local report. A reported RAM size alone cannot certify a physical PC.
"""
import argparse
import ctypes
import json
from pathlib import Path
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def memory():
    stats = (ctypes.c_uint64 * 8)()
    stats[0] = ctypes.sizeof(stats)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stats)):
        raise OSError("Unable to measure physical memory")
    return stats[1] // 2**20, stats[2] // 2**20


def exercise(folder, passes):
    sys.path.insert(0, str(ROOT/"installer"))
    from wizard import Session
    from adaptive_ocr import __version__
    total, available = memory()
    session = Session(folder, discover=False)
    install = session.install
    install.save_settings("fixed", ["windows"], True)
    install.sources["windows"] = dict(kind="system", path="Windows OCR")
    if install.estimate(["windows"]) != 0:
        raise RuntimeError("Missing offline image components")
    install.install("windows")
    files = [ROOT/"examples/first-page.png", *sorted((ROOT/"examples/papers").glob("*.png"))]
    if len(files) < 2:
        raise RuntimeError("Missing bundled examples")
    job = session.route("batch/open", dict(kind="images", engine="windows",
                                          parallel=True, pages=len(files)*passes))
    saved = {}
    minimum = available
    count = failures = differences = rejected = 0
    started = time.monotonic()
    def read(data):
        return session.route("batch/item", dict(token=job["token"], data=data, extension=".png"))
    try:
        for _ in range(passes):
            for i, file in enumerate(files):
                row = read(file.read_bytes())
                count += 1
                minimum = min(minimum, memory()[1])
                if row["status"] != "ok" or not row["reading"].strip():
                    failures += 1
                    continue
                result = tuple(row[k] for k in ("raw","reading","preview","warnings","review_required"))
                if saved.setdefault(i,result) != result:
                    differences += 1
            rejected += int(read(b"broken")["status"] == "error")
        probe = read(files[0].read_bytes())
        recovered = probe["status"] == "ok" and "adaptive" in probe["reading"].lower()
    finally:
        session.route("batch/end", dict(token=job["token"]))
    in_range = 3072 <= total <= 8192
    passed = (not failures and not differences and rejected == passes and recovered
              and not session.busy and session.batch is None
              and (not in_range or (install.low_resource and job["lanes"] == 1)))
    return dict(version=__version__, physical_memory_mib=total, available_at_start_mib=available,
                minimum_sampled_available_mib=minimum, within_low_ram_range=in_range,
                low_resource=install.low_resource, offered_lanes=job["lanes"], tested_lanes=1,
                files=len(files), passes=passes, reads=count, failed=failures, changes=differences,
                invalid_rejected=rejected, recovered=recovered, passed=passed,
                elapsed_seconds=round(time.monotonic()-started,2))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--passes", type=int, default=5)
    args=parser.parse_args()
    if sys.platform!="win32" or Path(sys.executable).resolve() != (ROOT/"runtime/python.exe").resolve():
        parser.error("Use the extracted Windows package runtime")
    if not 2 <= args.passes <= 100 or args.report.exists():
        parser.error("Use 2 to 100 passes and a new report filename")
    with tempfile.TemporaryDirectory() as tmp:
        result=exercise(Path(tmp),args.passes)
    with args.report.open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2)
    print(json.dumps(result))
    if not result["passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
