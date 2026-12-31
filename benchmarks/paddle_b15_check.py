"""Recompute b15 paired record counts, priority coverage and complex-card P95."""
import csv
import json
import math
from pathlib import Path
import re
from statistics import median


def load(name):
    with Path(__file__).with_name("beta15-" + name + ".csv").open(
            encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    indexed = {row["id"]: row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError(f"Duplicate IDs in {name}")
    return indexed


def fields(group, text):
    keys = {"panel": ("Asset code", "Offset"), "probe": ("Probe ID", "Level"),
            "challenge-panel": ("Item code", "Offset"), "challenge-probe": ("Part ID", "Level")}
    key, name = keys[group]
    code = re.search(r"(?im)^\s*" + key.replace(" ", r"\s+") + r":\s*(\S+)[ \t]*$", text)
    value = re.search(r"(?im)^\s*" + name + r":[ \t]*(\S+)[ \t]+(\S+)[ \t]*$", text)
    return [code[1] if code else "", value[1] if value else "", value[2] if value else ""]


def p95(times):
    return sorted(times)[math.ceil(.95 * len(times)) - 1]


def main():
    scores, readings, times = (load(name) for name in ("scores", "review", "latency"))
    sizes = {"panel": 60, "probe": 60, "challenge-panel": 48, "challenge-probe": 48}
    assert len(scores) == 1603
    assert set(readings) == {k for k, r in scores.items() if r["group"] in sizes}
    assert set(times) == {k for k, r in scores.items()
                          if r["group"] in ("panel", "probe") and int(r["rows"]) >= 4}
    for group, n in sizes.items():
        sample = [r for r in readings.values() if r["group"] == group]
        assert len(sample) == n
        results = []
        for method in ("direct", "b14", "b15"):
            correct = []
            for r in sample:
                ok = fields(group, r[method]) == json.loads(r["targets"])
                assert int(scores[r["id"]][method]) == ok
                correct.append(ok)
            results.append(sum(correct))
        flags = [bool(r["priority"]) for r in sample]
        print(group, "correct", results, "out of", n,
              "priority", sum(flags), "errors in priority", sum(
                  flagged and not ok for flagged, ok in zip(flags, correct)))
    for group in ("panel", "probe", "both"):
        sample = [r for r in times.values() if group == "both" or r["group"] == group]
        assert len(sample) == (60 if group == "both" else 30)
        for version in ("b14", "b15"):
            values = [[float(r["review_" + version + suffix]) for suffix in ("", "_r2", "_r3")]
                      for r in sample]
            print(group, version, "review P95 ms per pass", [p95(col) for col in zip(*values)],
                  "P95 of per-image medians", p95([median(row) for row in values]))


if __name__ == "__main__":
    main()
