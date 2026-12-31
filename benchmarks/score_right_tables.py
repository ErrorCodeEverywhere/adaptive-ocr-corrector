"""Score a fresh right_tables.cjs dataset against a completed batch JSON export."""
import argparse
import json
from pathlib import Path
import sys
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/ocr-context-corrector/scripts"))
from adaptive_ocr import evaluate_stages


def summarize(truth, results):
    by_name = {Path(row["name"]).name: row for row in results}
    expected = {sample["id"]+".png" for sample in truth}
    if (not truth or len(expected) != len(truth) or set(by_name) != expected
            or len(by_name) != len(results)):
        raise ValueError("Expected one complete, matching set of page results")
    groups = defaultdict(list)
    for sample in truth:
        row = by_name[sample["id"]+".png"]
        if row["status"] != "ok":
            raise ValueError("A page failed. Inspect the complete batch before scoring.")
        score = evaluate_stages({"final": row["final"]}, sample["ref"])
        groups[sample["group"]].append((score.reference_chars, score.stages[0].errors))
    for group, values in sorted(groups.items()):
        total = sum(n for n, _ in values)
        errors = sum(e for _, e in values)
        yield dict(group=group, pages=len(values), characters=total, errors=errors,
                   accuracy_pct=round(100-100*errors/total, 2),
                   exact=sum(e == 0 for _, e in values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("truth", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    data = json.loads(args.results.read_bytes())
    print(json.dumps(list(summarize(json.loads(args.truth.read_bytes()), data["items"])), indent=2))
