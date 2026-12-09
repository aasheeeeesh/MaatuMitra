"""Measure the complete local Voice endpoint on the frozen synthetic DEV WAVs."""

import argparse
import csv
import io
import json
import wave
from pathlib import Path

import httpx
import numpy as np

from integration.experiment1 import ROOT, digest


def run(results, audio_root, dest, port):
    records = json.loads((results / "context/manifest.json").read_text())
    previous = {
        r["id"]: r
        for r in map(json.loads, (results / "context/predictions.jsonl").read_text().splitlines())
    }
    dev = set((ROOT / "data/splits/dev.txt").read_text().split())
    assert len(records) == len(previous) == 160 and {e["conversation"] for e in records} <= dev
    dest.mkdir(parents=True, exist_ok=False)
    detail = []
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=120, trust_env=False) as client:
        st = client.get("/api/status").json()
        assert (
            st["speech"]["status"] == "ready"
            and st["speech"]["second_model_configured"]
            and [lang["lang"] for lang in st["languages"]] == ["kn"]
        )
        with (dest / "drafts.jsonl").open("x") as log:
            for e in records:
                wav = audio_root / e["audio_file"]
                assert digest(wav) == e["audio_sha256"]
                r = previous[e["audio_id"]]
                result = client.post(
                    "/api/transcribe?lang=kn&medicine_context=true",
                    content=wav.read_bytes(),
                    headers={"Content-Type": "audio/wav"},
                )
                result.raise_for_status()
                raw = result.json()
                d = raw["visit_draft"]
                assert not d.get("second_check_unavailable")
                meds = [f for f in d["fields"] if f["type"] == "medicine"]
                automatic = {f["name"] for f in meds}
                filled = {f["name"] for f in meds if f.get("origin")}
                secondary = {
                    f["name"] for f in meds if f.get("origin") == "confirmed_on_audio_excerpt"
                }
                assert all(
                    f["status"] == "mentioned"
                    and f["dose"] is None
                    and f["days"] is None
                    and f["evidence"] in raw["text"]
                    for f in meds
                    if f.get("origin")
                )
                pending = {s["drug"] for s in d["suggestions"]}
                assert not pending & automatic
                gold = set(r["reference"])
                detail.append(
                    dict(
                        id=r["id"],
                        variant=r["variant"],
                        expected=len(gold),
                        filled_correct=len(automatic & gold),
                        filled_wrong=len(automatic - gold),
                        new_correct=len(filled & gold),
                        new_wrong=len(filled - gold),
                        second_correct=len(secondary & gold),
                        pending_correct=len(pending & gold),
                        pending_wrong=len(pending - gold),
                        unseen=len(gold - pending - automatic),
                        seconds=raw["seconds"],
                        duration=e["duration_s"],
                        same_raw_text=raw["text"] == r["raw"]["text"],
                    )
                )
                log.write(
                    json.dumps(
                        dict(
                            id=r["id"],
                            raw_text=raw["text"],
                            fields=d["fields"],
                            suggestions=d["suggestions"],
                        ),
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                log.flush()
        for name, pcm in (
            ("silence", np.zeros(32000)),
            ("noise", np.random.default_rng(29).normal(0, 0.04, 32000)),
        ):
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, "wb") as w:
                w.setparams((1, 2, 16000, 0, "NONE", "NONE"))
                w.writeframes((pcm * 32767).astype("<i2").tobytes())
            response = client.post(
                "/api/transcribe?lang=kn&medicine_context=true", content=wav_buffer.getvalue()
            )
            response.raise_for_status()
            item = response.json()
            assert (
                not item["speech"]
                and not item["medicine_candidates"]
                and not item.get("visit_draft", {}).get("fields")
            ), name
    with (dest / "per-recording.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(detail[0]))
        writer.writeheader()
        writer.writerows(detail)
    summary = {}
    for var in ("all", "clean", "white_snr10"):
        group = [r for r in detail if var == "all" or r["variant"] == var]
        keys = [
            "expected",
            "filled_correct",
            "filled_wrong",
            "new_correct",
            "new_wrong",
            "second_correct",
            "pending_correct",
            "pending_wrong",
            "unseen",
            "same_raw_text",
        ]
        summary[var] = {k: sum(r[k] for r in group) for k in keys}
        summary[var].update(
            n=len(group),
            median_s=float(np.median([r["seconds"] for r in group])),
            p95_s=float(np.quantile([r["seconds"] for r in group], 0.95)),
            rtf=sum(r["seconds"] for r in group) / sum(r["duration"] for r in group),
        )
    (dest / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary["all"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("results", "audio_root", "dest"):
        p.add_argument(k, type=Path)
    p.add_argument("--port", type=int, default=8331)
    a = p.parse_args()
    run(a.results, a.audio_root, a.dest, a.port)
