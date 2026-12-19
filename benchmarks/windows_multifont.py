"""Recalculate the published per-group counts without original passages or OCR."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median


def summary(rows):
    n = sum(int(row["characters"]) for row in rows)
    before = [int(row["errors_a7"]) for row in rows]
    after = [int(row["errors_a8"]) for row in rows]
    result = dict(images=len(rows), characters=n, errors=(sum(before),sum(after)),
                  accuracy=[round(100-100*sum(v)/n,2) for v in (before,after)],
                  exact=(before.count(0),after.count(0)),
                  improved=sum(a>b for a,b in zip(before,after)),
                  worse=sum(a<b for a,b in zip(before,after)),
                  lost=sum(a==0 and b>0 for a,b in zip(before,after)),
                  unflagged=sum(int(r["post_errors_a8"])>0 and not int(r["review_a8"]) for r in rows),
                  median_ms=[round(median(float(r[k]) for r in rows),2) for k in ("ms_a7","ms_a8")])
    if all(row["single_choice"] for row in rows):
        result["single_worse_than_prepared"] = sum(
            int(r["single_learned_errors"])>int(r["single_prepared_errors"]) for r in rows)
        result["prepared_single_page"] = [
            round(100-100*sum(int(r[k]) for r in rows)/n,2)
            for k in ("single_prepared_errors","single_learned_errors","page_learned_errors")]
    return result


if __name__ == "__main__":
    groups = defaultdict(list)
    with Path(__file__).with_name("windows-multifont.csv").open(encoding="utf8",newline="") as f:
        for row in csv.DictReader(f):
            groups[row["group"]].append(row)
    for name, rows in groups.items():
        print(name, summary(rows))
        for font in sorted({row["font"] for row in rows}):
            subset = [row for row in rows if row["font"]==font]
            print(" ", font, summary(subset)["accuracy"])
