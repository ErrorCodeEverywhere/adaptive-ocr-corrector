"""Recompute b17 paired record counts, priority coverage and complex-card P95."""
import csv
import json
import math
from pathlib import Path
import re


def load(name):
    with Path(__file__).with_name("beta17-" + name + ".csv").open(
            encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    indexed = {row["id"]: row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError(f"Duplicate IDs in {name}")
    return indexed


def fields(group, text):
    keys = {"panel": ("Asset code", "Offset"), "probe": ("Probe ID", "Level"),
            "challenge-panel": ("Item code", "Offset"), "challenge-probe": ("Part ID", "Level")}
    key, name = keys[group.replace('control-', 'challenge-').replace('fonts-', '')]
    code = re.search(r"(?im)^\s*" + key.replace(" ", r"\s+") + r":\s*(\S+)[ \t]*$", text)
    value = re.search(r"(?im)^\s*" + name + r":[ \t]*(\S+)[ \t]+(\S+)[ \t]*$", text)
    return [code[1] if code else "", value[1] if value else "", value[2] if value else ""]


def p95(times):
    return sorted(times)[math.ceil(.95 * len(times)) - 1]


def main():
    scores, readings, times = (load(name) for name in ("scores", "review", "latency"))
    sizes = {"panel": 60, "probe": 60, "challenge-panel": 48, "challenge-probe": 48,
             "control-panel": 48, "control-probe": 48, "fonts-panel": 60, "fonts-probe": 60}
    assert len(scores) == 2035
    assert set(readings) == {k for k, r in scores.items() if r["group"] in sizes}
    assert set(times) == {k for k, r in scores.items()
                          if r["group"] in ("panel", "probe") and int(r["rows"]) >= 4}
    for group, n in sizes.items():
        sample = [r for r in readings.values() if r["group"] == group]
        assert len(sample) == n
        results = []
        for method in ("direct", "b16", "b17"):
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

    # ID-only subgroups. Record accuracy above also requires the value and unit.
    groups = {"repeated": [], "mixed": [], "single": [], "other": []}
    for r in readings.values():
        if not r["group"].startswith("challenge-"):
            continue
        code = json.loads(r["targets"])[0]
        prefix = code.split("-")[0]
        category = ("single" if len(prefix) == 1 else "mixed" if any(c.isdigit() for c in prefix)
                    else "repeated" if len(set(prefix)) == 1 else "other")
        groups[category].append([fields(r["group"], r[m])[0] == code
                                 for m in ("direct", "b16", "b17")])
    for name, group in groups.items():
        print(name, "IDs", list(map(sum, zip(*group))), "out of", len(group))
    for group in ("panel", "probe", "both"):
        sample = [r for r in times.values() if group == "both" or r["group"] == group]
        assert len(sample) == (60 if group == "both" else 30)
        print(group, "review P95 ms", [p95([float(r["review_"+v]) for r in sample])
                                      for v in ("b16", "b17")])
    for column in ("fixed", "lost", "field_loss", "loss_raw", "field_raw_loss", "silent"):
        print(column, sum(int(row[column]) for row in scores.values()))


if __name__ == "__main__":
    main()
