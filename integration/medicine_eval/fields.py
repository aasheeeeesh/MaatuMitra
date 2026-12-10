"""Check whether each drug on a structured draft carries its own annotated value."""

import argparse
import csv
import json
from pathlib import Path

from integration.experiment1 import ROOT


def compare(gold, fields):
    direct = {f["name"]: f for f in fields if f["type"] == "medicine"}
    results = []
    for m in gold:
        pred = direct.get(m["drug"], {})
        dose = pred.get("dose") or ""
        parts = dose.split()
        values = {
            "negated": str(bool(m["negated"])).lower() if m.get("negated") is not None else "",
            "dose_value": format(float(m["dose_value"]), "g")
            if m.get("dose_value") is not None
            else "",
            "dose_unit": m.get("dose_unit") or "",
        }
        predicted = {
            "negated": str(pred["status"] == "not_taken").lower()
            if pred.get("status") in ("taken", "not_taken")
            else "",
            "dose_value": parts[0] if len(parts) == 2 else "",
            "dose_unit": parts[1] if len(parts) == 2 else "",
        }
        for key, ref in values.items():
            results.append(
                dict(
                    drug=m["drug"],
                    field=key,
                    gold=ref,
                    predicted=predicted[key],
                    result=("extra" if predicted[key] else "unlabelled")
                    if not ref
                    else "correct"
                    if ref == predicted[key]
                    else "wrong"
                    if predicted[key]
                    else "missing",
                )
            )
    return results


def main(folder):
    entries = {e["audio_id"]: e for e in json.loads((folder / "context/manifest.json").read_text())}
    rows = []
    for line in (folder / "context/predictions.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["status"] != "completed":
            continue
        gold = json.loads((ROOT / entries[r["id"]]["gold_file"]).read_text())["gold_record"][
            "medications"
        ]
        for item in compare(gold, r["fields"]):
            rows.append(dict(id=r["id"], variant=r["variant"], **item))
    with (folder / "per-medication-fields.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    main(p.parse_args().folder)
