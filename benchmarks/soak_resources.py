"""Monitor a packaged Windows OCR soak run from a separate Python with psutil.

Use a fresh output folder. No user images, recognized text, paths, process IDs
or credentials are recorded. Working sets may count shared pages twice.
"""
import argparse
import csv
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("rss", "private", "handles", "threads")
ROLES = ("controller", "worker", "powershell")
MIB = 1024**2


def windows(samples, interval=300):
    """Summarize complete, simultaneous samples only. Preserve the final short block."""
    block = {}
    index = 0
    prev = -1
    for second, readings in samples:
        if second <= prev or second < 0:
            raise ValueError("Expected increasing elapsed seconds")
        prev = second
        if set(readings) != set(ROLES):
            raise ValueError("Incomplete process sample")
        current = second // interval
        if block and current != index:
            yield from _rows(index * interval, block)
            block = {}
        index = current
        block[second] = readings
    if block:
        yield from _rows(index * interval, block)


def _rows(start, block):
    for name in (*ROLES, "sum"):
        def values(key):
            for snapshot in block.values():
                if name == "sum":
                    yield sum(snapshot[role][key] for role in ROLES)
                else:
                    yield snapshot[name][key]
        row = dict(start_s=start, last_s=max(block), role=name, samples=len(block))
        for key in FIELDS:
            series = list(values(key))
            divisor = MIB if key in ("rss", "private") else 1
            field = key + ("_MiB" if divisor == MIB else "")
            row[field + "_median"] = round(median(series) / divisor, 3)
            row[field + "_max"] = round(max(series) / divisor, 3)
        yield row


def save_windows(path, samples):
    rows = iter(windows(samples))
    first = next(rows, None)
    if first is None:
        raise ValueError("Run longer to capture the complete worker tree")
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(first), lineterminator="\n")
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def snapshot(proc):
    # Look only within the run we started. Ignore console hosts.
    workers = [p for p in proc.children() if p.name().lower() == "python.exe"]
    if len(workers) != 1:
        return None
    readers = [p for p in workers[0].children() if p.name().lower() == "powershell.exe"]
    if len(readers) != 1:
        return None
    tree = (proc, workers[0], readers[0])
    readings = {}
    for role, child in zip(ROLES, tree):
        mem = child.memory_info()
        readings[role] = dict(rss=mem.rss, private=mem.private,
                              handles=child.num_handles(), threads=child.num_threads())
    return tree, readings


def observe(proc, stream, psutil):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["elapsed_s", "generation", "role", *FIELDS])
    generations = []
    start = time.monotonic()
    while proc.poll() is None:
        try:
            sample = snapshot(proc)
        except psutil.NoSuchProcess:
            sample = None
        if sample:
            tree, readings = sample
            # Installation may run a short probe before the real worker.
            if not generations or tree != generations[-1][0]:
                generations.append((tree, []))
            elapsed = int(time.monotonic() - start)
            for name, record in readings.items():
                writer.writerow([elapsed, len(generations), name, *(record[k] for k in FIELDS)])
            stream.flush()
            generations[-1][1].append((elapsed, readings))
        try:
            proc.wait(timeout=5)
        except psutil.TimeoutExpired:
            pass
    if proc.returncode:
        raise RuntimeError("Soak run failed. Inspect the last completed pass.")
    if not generations:
        raise RuntimeError("No complete samples. Try a longer run.")
    time.sleep(4)
    if any(p.is_running() for tree, _ in generations for p in tree[1:]):
        raise RuntimeError("A sampled worker is still running after exit")
    # Do not join data from different processes into a single memory trend.
    if sum(len(group) > 1 for _, group in generations) > 1:
        raise RuntimeError("Multiple persistent worker trees. Inspect generations in samples.csv")
    return max((group for _, group in reversed(generations)), key=len)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pages", type=int, default=100000)
    parser.add_argument("--minutes", type=int, default=120)
    parser.add_argument("--idle", type=int, default=60)
    args = parser.parse_args()
    runtime = ROOT / "runtime/python.exe"
    if sys.platform != "win32" or not runtime.is_file():
        parser.error("Run from the extracted Windows package")
    if min(args.pages, args.minutes, args.idle) < 0:
        parser.error("Use nonnegative limits")
    try:
        import psutil
    except ImportError:
        parser.error("Use a separate Python environment with psutil")
    args.output.mkdir()
    cmd = [str(runtime), "-I", "-B", "-X", "utf8", str(ROOT / "benchmarks/soak.py"),
           str(args.folder), str(args.output / "passes.jsonl"), "--passes", "1", "--pages", str(args.pages),
           "--minutes", str(args.minutes), "--idle", str(args.idle)]
    with (args.output / "samples.csv").open("x", encoding="utf8", newline="") as stream:
        proc = psutil.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            samples = observe(proc, stream, psutil)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait()
    save_windows(args.output / "windows.csv", samples)


if __name__ == "__main__":
    main()
