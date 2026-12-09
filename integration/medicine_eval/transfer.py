"""Test the fixed span matcher on a disjoint set of archived v8 transcripts."""

import csv
import json
from pathlib import Path

from integration.drug_suggestions import extra_suggestions
from integration.experiment1 import ROOT


def run(out):
    root = ROOT / "results/v8/confirmation/protected_lm_a05_b05_RW"
    prior = {
        r["conversation"]
        for r in json.loads(
            (ROOT / "results/experiment1_20261116_v2/input_manifest.json").read_text()
        )["entries"]
    }
    table = []
    for path in sorted(root.glob("*.json")):
        saved = json.loads(path.read_text())
        e = saved["input"]
        if e["variant"] == "non_speech":
            assert not extra_suggestions(saved["transcript"]["text"], saved["suggestions"], [])
            continue
        assert e["conversation"] not in prior
        gold = json.loads((ROOT / "data/gold_v2" / (e["conversation"] + ".json")).read_text())
        ref = {m["drug"] for m in gold["gold_record"]["medications"]}
        direct = {m["drug"] for m in saved["record"]["medications"]}
        for arm, candidates in [
            ("published", saved["suggestions"]),
            (
                "added_spans",
                extra_suggestions(saved["transcript"]["text"], saved["suggestions"], direct),
            ),
        ]:
            guesses = {s["drug"] for s in candidates} - direct
            table.append(
                dict(
                    id=e["id"],
                    cid=e["conversation"],
                    variant=e["variant"],
                    arm=arm,
                    reference=len(ref),
                    direct=len(ref & direct),
                    false_direct=len(direct - ref),
                    recovered=len((ref - direct) & guesses),
                    false_suggestions=len(guesses - ref),
                    missed=len(ref - direct - guesses),
                )
            )
    assert len({r["cid"] for r in table}) == 40 and len(table) == 160
    with (out / "transfer-v8.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    for arm in ["published", "added_spans"]:
        rows = [r for r in table if r["arm"] == arm]
        print(
            arm,
            {
                k: sum(r[k] for r in rows)
                for k in [
                    "reference",
                    "direct",
                    "false_direct",
                    "recovered",
                    "false_suggestions",
                    "missed",
                ]
            },
        )


if __name__ == "__main__":
    import sys

    run(Path(sys.argv[1]))
