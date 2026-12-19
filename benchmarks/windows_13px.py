"""Recalculate the paired 13 px regression report with the standard library."""
from collections import defaultdict
import csv
from pathlib import Path


def summary(rows):
    before = [int(row["errors_a6"]) for row in rows]
    after = [int(row["errors_a7"]) for row in rows]
    n = sum(int(row["characters"]) for row in rows)
    return dict(images=len(rows), characters=n, errors_a6=sum(before), errors_a7=sum(after),
                accuracy_a6=round(100-100*sum(before)/n, 2),
                accuracy_a7=round(100-100*sum(after)/n, 2),
                perfect_a6=before.count(0), perfect_a7=after.count(0),
                improved=sum(x>y for x,y in zip(before,after)),
                worse=sum(x<y for x,y in zip(before,after)),
                lost_perfect=sum(x==0 and y>0 for x,y in zip(before,after)),
                unflagged=sum(int(row["post_errors_a7"])>0 and not int(row["review_a7"])
                              for row in rows))


if __name__ == "__main__":
    groups = defaultdict(list)
    with Path(__file__).with_name("windows-13px.csv").open(encoding="utf8", newline="") as data:
        for row in csv.DictReader(data):
            groups[row["group"]].append(row)
    for name, rows in groups.items():
        print(name, summary(rows))
