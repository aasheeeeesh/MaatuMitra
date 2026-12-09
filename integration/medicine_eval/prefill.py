"""Replay the actual draft endpoint on frozen, previously exposed synthetic DEV recordings."""

import argparse
import csv
import json
import os
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from integration.experiment1 import ROOT, digest


def replay(results, output):
    output.mkdir(exist_ok=False, parents=True)
    source = results / "context/predictions.jsonl"
    entries = {
        e["audio_id"]: e for e in json.loads((results / "context/manifest.json").read_text())
    }
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    assert len(rows) == len(entries) == len({r["id"] for r in rows}) == 160
    dev = set((ROOT / "data/splits/dev.txt").read_text().split())
    assert len({e["conversation"] for e in entries.values()}) == 80
    assert {e["conversation"] for e in entries.values()} <= dev
    sys.path.insert(0, str(ROOT / "voice_prototype/server"))
    secondary_path = (
        ROOT / "results/experiment1_20261116_v2/full/vaani_fastconformer_tdt_int8/predictions.jsonl"
    )
    secondary = {r["audio_id"]: r for r in map(json.loads, secondary_path.read_text().splitlines())}
    assert secondary.keys() == entries.keys()
    shadow = []
    details = []
    with tempfile.TemporaryDirectory() as directory:
        os.environ.update(
            MAATUMITRA_DATA_DIR=directory, MAATUMITRA_SPEECH="off", MAATUMITRA_DEMO_VISITS="off"
        )
        import extract
        from main import app
        from medicine_context import span_proposals

        client = TestClient(app)
        for r in rows:
            assert r["status"] == "completed" and entries[r["id"]]["conversation"] == r["cid"]
            raw = r["raw"]
            res = client.post(
                "/api/extract",
                json=dict(
                    text=raw["text"],
                    words=raw["words"],
                    medicine_candidates=raw["medicine_candidates"],
                ),
            )
            res.raise_for_status()
            draft = res.json()
            fields = [f for f in draft["fields"] if f["type"] == "medicine"]
            direct = {f["name"] for f in fields if not f.get("origin")}
            new = [f for f in fields if f.get("origin") == "matched_audio_and_spelling"]
            assert all(
                f["status"] == "mentioned"
                and f["dose"] is None
                and f["days"] is None
                and f["check"] == "needs_check"
                and f["evidence"] in raw["text"]
                for f in new
            )
            promoted = {f["name"] for f in new}
            suggestions = {c["drug"] for c in draft["suggestions"]}
            assert not (direct & promoted or direct & suggestions or promoted & suggestions)
            gold = set(r["reference"])
            previous = {c["drug"] for c in r["arms"]["combined"]}
            assert promoted | suggestions == previous
            other = secondary[r["id"]]
            assert other["status"] == "completed" and other["conversation"] == r["cid"]
            words = other["transcript"]["text"].split()
            exact = {
                f["name"]
                for f in extract.extract(" ".join(words), "kn")["fields"]
                if f["type"] == "medicine"
            }
            spelled = {c["drug"] for c in span_proposals([{"text": w} for w in words])}
            eligible = {
                c["drug"]
                for c in draft["suggestions"]
                if c.get("audio_start") is not None and c.get("audio_end") is not None
            }
            for mode, second_names in (("exact", exact), ("exact_or_spelling", exact | spelled)):
                hits = eligible & second_names
                shadow.append(
                    dict(
                        id=r["id"],
                        mode=mode,
                        names="|".join(sorted(hits)),
                        correct=len(hits & gold),
                        wrong=len(hits - gold),
                        remaining_correct=len((suggestions - hits) & gold),
                        remaining_wrong=len(suggestions - hits - gold),
                    )
                )
            details.append(
                dict(
                    id=r["id"],
                    conversation=r["cid"],
                    family=entries[r["id"]]["family"],
                    variant=r["variant"],
                    expected=len(gold),
                    prior_correct=len(direct & gold),
                    prior_wrong=len(direct - gold),
                    prefill_correct=len(promoted & gold),
                    prefill_wrong=len(promoted - gold),
                    remaining_correct_suggestions=len(suggestions & gold),
                    remaining_wrong_suggestions=len(suggestions - gold),
                    remaining_unseen=len(gold - direct - promoted - suggestions),
                    promoted="|".join(sorted(promoted)),
                )
            )
        for name in ("silence", "noise"):
            raw = json.loads((results / "context" / (name + ".json")).read_text())
            resp = client.post(
                "/api/extract",
                json=dict(
                    text=raw["text"],
                    words=raw["words"],
                    medicine_candidates=raw["medicine_candidates"],
                ),
            )
            resp.raise_for_status()
            assert not resp.json()["fields"] and not resp.json()["suggestions"]
    with (output / "per-recording.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    with (output / "second-model-replay.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(shadow[0]))
        writer.writeheader()
        writer.writerows(shadow)
    counts = {}
    for variant in ("all", "clean", "white_snr10"):
        batch = [r for r in details if variant == "all" or r["variant"] == variant]
        counts[variant] = {
            k: sum(row[k] for row in batch) for k in batch[0] if isinstance(batch[0][k], int)
        }
        counts[variant]["recordings"] = len(batch)
        counts[variant]["recordings_with_prefill"] = sum(bool(row["promoted"]) for row in batch)
        counts[variant]["distinct_promoted"] = len(
            {p for row in batch for p in row["promoted"].split("|") if p}
        )
    summary = dict(
        source_sha256=digest(source), n_conversations=80, controls_checked=2, counts=counts
    )
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(counts["all"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    replay(args.results, args.out)
