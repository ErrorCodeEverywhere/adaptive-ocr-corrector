"""Recompute Windows OCR paired timings and reject any output changes."""
from collections import defaultdict
from pathlib import Path
import csv
from statistics import median


def percentile(values, fraction):
    ordered=sorted(values)
    i=(len(ordered)-1)*fraction
    a=int(i)
    return ordered[a]+(ordered[min(a+1,len(ordered)-1)]-ordered[a])*(i-a)


def main():
    groups=defaultdict(list)
    with Path(__file__).with_name("windows-speed.csv").open(encoding="utf8",newline="") as f:
        for row in csv.DictReader(f):
            if (any(row[key]!="1" for key in ("same_text","same_flags","same_boxes"))
                    or row["errors_a10"]!=row["errors_a11"]
                    or row["post_errors_a10"]!=row["post_errors_a11"]):
                raise ValueError("Output mismatch in "+row["group"]+" page "+row["page"])
            groups[row["group"]].append(row)
    for name,rows in groups.items():
        n=sum(int(row["reference_chars"]) for row in rows)
        errors=sum(int(row["errors_a11"]) for row in rows)
        old,new=([float(row[key]) for row in rows] for key in ("ms_a10","ms_a11"))
        print(name,len(rows),dict(accuracy=round(100-100*errors/n,2),
              medians=[round(median(v),2) for v in (old,new)],
              p95=[round(percentile(v,.95),2) for v in (old,new)],
              saved_pct=round(100-100*median(new)/median(old),2)))


if __name__=="__main__":
    main()
