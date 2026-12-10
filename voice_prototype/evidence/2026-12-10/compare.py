"""Compare two live_prefill runs on the same 160 recordings (paired by recording id)."""

import csv
import json
import sys
from pathlib import Path

a, b = Path(sys.argv[1]), Path(sys.argv[2])


def rows(p):
    return {r["id"]: r for r in csv.DictReader(open(p / "per-recording.csv", encoding="utf-8"))}


ra, rb = rows(a), rows(b)
sa, sb = json.loads((a / "summary.json").read_text()), json.loads((b / "summary.json").read_text())
keys = [
    "expected",
    "filled_correct",
    "filled_wrong",
    "pending_correct",
    "pending_wrong",
    "unseen",
    "same_raw_text",
    "median_s",
    "p95_s",
]
print("| measure | variant | before | after |")
print("|---|---|---:|---:|")
for v in ("all", "clean", "white_snr10"):
    for k in keys:
        x, y = sa[v][k], sb[v][k]
        f = (lambda z: f"{z:.2f}") if isinstance(x, float) else str
        print(f"| {k} | {v} | {f(x)} | {f(y)} |")
print()
changed = [
    i
    for i in ra
    if any(
        ra[i][k] != rb[i][k]
        for k in ("filled_correct", "filled_wrong", "pending_correct", "pending_wrong", "unseen")
    )
]
print("recordings whose counts changed:", len(changed))
for i in changed:
    print(
        i,
        {
            k: (ra[i][k], rb[i][k])
            for k in (
                "filled_correct",
                "filled_wrong",
                "pending_correct",
                "pending_wrong",
                "unseen",
            )
            if ra[i][k] != rb[i][k]
        },
    )
da = {
    json.loads(x)["id"]: json.loads(x)["raw_text"]
    for x in open(a / "drafts.jsonl", encoding="utf-8")
}
db = {
    json.loads(x)["id"]: json.loads(x)["raw_text"]
    for x in open(b / "drafts.jsonl", encoding="utf-8")
}
print("identical raw transcripts between runs:", sum(da[i] == db[i] for i in da), "/", len(da))
