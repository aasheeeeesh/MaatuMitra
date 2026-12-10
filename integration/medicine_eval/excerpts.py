"""Run the second acoustic model on the real source spans of frozen DEV candidates only."""

import argparse
import csv
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

from integration.experiment1 import ROOT, digest


def run(results, audio_root, model_dir, out):
    out.mkdir(exist_ok=False, parents=True)
    records = {
        e["audio_id"]: e for e in json.loads((results / "context/manifest.json").read_text())
    }
    rows = [json.loads(s) for s in (results / "context/predictions.jsonl").read_text().splitlines()]
    assert len(records) == len(rows) == len({r["id"] for r in rows}) == 160
    dev = set((ROOT / "data/splits/dev.txt").read_text().split())
    sys.path.insert(0, str(ROOT / "voice_prototype/server"))
    from medicine_relisten import check_audio, load_model
    from speech import read_wav

    model = load_model(model_dir)
    detail = []
    with tempfile.TemporaryDirectory() as temp:
        os.environ.update(
            MAATUMITRA_DATA_DIR=temp, MAATUMITRA_SPEECH="off", MAATUMITRA_DEMO_VISITS="off"
        )
        from main import app

        client = TestClient(app)
        with (out / "predictions.jsonl").open("x") as f:
            for row in rows:
                e = records[row["id"]]
                wav = audio_root / e["audio_file"]
                assert (
                    e["conversation"] == row["cid"]
                    and row["cid"] in dev
                    and digest(wav) == e["audio_sha256"]
                )
                raw = row["raw"]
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
                before = {c["drug"] for c in draft["suggestions"]}
                gold = set(row["reference"])
                pcm = read_wav(wav.read_bytes())
                started = time.perf_counter()
                logs = check_audio(draft, raw, pcm, model)
                elapsed = time.perf_counter() - started
                accepted = {v["drug"] for v in logs if v["promoted"]}
                pending = {s["drug"] for s in draft["suggestions"]}
                assert accepted | pending == before and not accepted & pending
                detail.append(
                    dict(
                        id=row["id"],
                        variant=row["variant"],
                        correct=len(accepted & gold),
                        wrong=len(accepted - gold),
                        pending_correct=len(pending & gold),
                        pending_wrong=len(pending - gold),
                        n_run=len(logs),
                        errors=sum("error" in x for x in logs),
                        seconds=elapsed,
                    )
                )
                f.write(json.dumps(dict(id=row["id"], checks=logs), ensure_ascii=False) + "\n")
            import numpy as np

            for n in ("silence", "noise"):
                raw = json.loads((results / "context" / (n + ".json")).read_text())
                d = client.post(
                    "/api/extract",
                    json=dict(
                        text=raw["text"],
                        words=raw["words"],
                        medicine_candidates=raw["medicine_candidates"],
                    ),
                ).json()
                assert (
                    not check_audio(d, raw, np.zeros(32000, dtype=np.float32), model)
                    and not d["fields"]
                    and not d["suggestions"]
                )
    with (out / "per-recording.csv").open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(detail[0]))
        w.writeheader()
        w.writerows(detail)
    counts = {
        k: sum(r[k] for r in detail)
        for k in (
            "correct",
            "wrong",
            "pending_correct",
            "pending_wrong",
            "n_run",
            "errors",
            "seconds",
        )
    }
    (out / "summary.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(counts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("results", "audio_root", "model_dir", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    run(a.results, a.audio_root, a.model_dir, a.out)
