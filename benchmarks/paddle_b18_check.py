"""Recompute b18 paired record counts, priority coverage and complex-card P95."""
import csv
import json
import math
from statistics import median
from pathlib import Path
import re


def load(name):
    with Path(__file__).with_name("beta18-" + name + ".csv").open(
            encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    indexed = {row["id"]: row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError(f"Duplicate IDs in {name}")
    return indexed


def fields(group, text):
    keys = {"panel": ("Asset code", "Offset"), "probe": ("Probe ID", "Level"),
            "challenge-panel": ("Item code", "Offset"), "challenge-probe": ("Part ID", "Level")}
    key, name = keys[("challenge-" if group.startswith(("control-","challenge-","boundary-")) else "")+group.split("-")[-1]]
    code = re.search(r"(?im)^\s*" + key.replace(" ", r"\s+") + r":\s*(\S+)[ \t]*$", text)
    value = re.search(r"(?im)^\s*" + name + r":[ \t]*(\S+)[ \t]+(\S+)[ \t]*$", text)
    return [code[1] if code else "", value[1] if value else "", value[2] if value else ""]


def p95(times):
    return sorted(times)[math.ceil(.95 * len(times)) - 1]


def main():
    scores, readings, times = (load(name) for name in ("scores", "review", "latency"))
    sizes = {"panel": 60, "probe": 60, "challenge-panel": 48, "challenge-probe": 48,
             "control-panel": 48, "control-probe": 48, "fonts-panel": 60, "fonts-probe": 60,
             "extra-panel": 60, "extra-probe": 60, "unseen-panel": 60, "unseen-probe": 60,
             "boundary-panel": 48, "boundary-probe": 48}
    assert len(scores) == 3451
    assert set(readings) == {k for k, r in scores.items() if r["group"] in sizes}
    assert len({r['sha256'] for r in readings.values()}) == len(readings)
    assert not {r['sha256'] for r in readings.values()}.intersection(
        r['sha256'] for k, r in scores.items() if k not in readings)
    assert all(r['sha256'] == scores[k]['sha256'] for k, r in readings.items())
    assert set(times) == {k for k, r in scores.items()
                          if r["group"] in ("panel", "probe") and int(r["rows"]) >= 4}
    for group, n in sizes.items():
        sample = [r for r in readings.values() if r["group"] == group]
        assert len(sample) == n
        results = []
        for method in ("direct", "b17", "b18"):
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
                                 for m in ("direct", "b17", "b18")])
    for name, group in groups.items():
        print(name, "IDs", list(map(sum, zip(*group))), "out of", len(group))
    boundary = [r for r in readings.values() if r["group"].startswith("boundary-")]
    for token in sorted({json.loads(r["targets"])[0].split("-")[0] for r in boundary}):
        sample = [r for r in boundary if json.loads(r["targets"])[0].startswith(token+"-")]
        results = [sum(fields(r["group"], r[m])[0] == json.loads(r["targets"])[0]
                       for r in sample) for m in ("direct", "b17", "b18")]
        print("prefix", token, results, "out of", len(sample))
    for group in ("panel", "probe", "both"):
        sample = [r for r in times.values() if group == "both" or r["group"] == group]
        assert len(sample) == (60 if group == "both" else 30)
        print(group, "review P95 ms", [p95([float(r["review_"+v]) for r in sample])
                                      for v in ("b17", "b18")])
        for version in ("b17", "b18"):
            medians = [median(float(row["review_" + version + suffix])
                              for suffix in ("", "_r2", "_r3")) for row in sample]
            print(group, version, "P95 of per-image medians", p95(medians))
    font_groups = ("panel", "probe", "fonts-panel", "fonts-probe", "extra-panel", "extra-probe",
                   "unseen-panel", "unseen-probe")
    for family in sorted({r["font"] for r in readings.values() if r["group"] in font_groups}):
        subset = [scores[k] for k, r in readings.items() if r["font"] == family and r["group"] in font_groups]
        assert len(subset) == 20
        print(family, [sum(int(row[key]) for row in subset) for key in ("direct", "b17", "b18")])
    for column in ("fixed", "lost", "field_loss", "loss_raw", "field_raw_loss", "silent"):
        print(column, sum(int(row[column]) for row in scores.values()))


if __name__ == "__main__":
    main()
