"""Paired DEV-only decoder comparison; frozen v1 results are never overwritten."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from contracts.validate import validate_doc
from integration.pipeline import write_json
from m1_data.audio_build import materialise_row
from m1_data.audio_dsp import SR, write_wav
from m2_asr.asr.guard import DevGuard
from m2_asr.asr.models import MODELS
from m2_asr.asr.whisper_ct2 import FasterWhisperAdapter
from m5_backend.app.config import read_env_file
from m7_eval.asr_metrics import CLASSES, load_terms, utterance_metrics
from m7_eval.stats import paired_bootstrap

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v2/asr_dev"
SEED = 20261115
CONFIGS = {
    "greedy": (1, False, False),
    "beam3": (3, False, False),
    "beam3_glossary": (3, True, False),
    "beam3_vad": (3, False, True),
}


def plan() -> list[dict]:
    ids = set((ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())
    rows = [
        json.loads(line)
        for line in (ROOT / "data/audio_index/tts_index.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    pool = sorted({r["conv_id"] for r in rows if r["split"] == "dev" and r["variant"] == "clean"})
    rng = random.Random(SEED)  # noqa: S311
    chosen = [
        rng.choice([cid for cid in pool if cid.split("-")[1].startswith(category)])
        for category in "abcdefghi"
    ]
    assert set(chosen) <= ids
    return sorted(
        [
            r
            for r in rows
            if r["conv_id"] in chosen
            and r["voice"] == "mms_kan_base"
            and r["variant"] in ("clean", "white_snr10")
        ],
        key=lambda r: r["audio_id"],
    )


def glossary() -> str:
    with (ROOT / "data/lexicon/drugs.csv").open(encoding="utf-8") as fh:
        names = [r["generic_en"] for r in csv.DictReader(fh)]
    return "Kannada health conversation. Medicine vocabulary: " + ", ".join(names[:16]) + "."


def run(config: str):
    selected = plan()
    write_json(
        {
            "seed": SEED,
            "scope": "DEV only; synthetic script-intent references, unvalidated Kannada",
            "audio_ids": [r["audio_id"] for r in selected],
            "configs": CONFIGS,
            "glossary": glossary(),
        },
        OUT / "plan.json",
    )
    entries = []
    for row in selected:
        path = ROOT / row["file"]
        if not path.exists():
            path = OUT / "audio" / row["variant"] / f"{row['conv_id']}.wav"
            materialise_row(ROOT, row, path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("DEV audio hash mismatch")
        DevGuard(ROOT).check(path)
        reference = json.loads(
            (ROOT / f"data/transcripts/gold/{row['conv_id']}__gold.json").read_text(
                encoding="utf-8"
            )
        )["text"]
        entries.append(
            {
                "id": row["audio_id"],
                "path": path,
                "reference": reference,
                "conversation": row["conv_id"],
                "variant": row["variant"],
            }
        )
    for name, samples in (
        ("silence", np.zeros(SR * 2)),
        ("noise", np.random.default_rng(SEED).normal(0, 0.05, SR * 2)),
    ):
        path = OUT / "audio" / f"control-{name}.wav"
        write_wav(path, samples)
        entries.append(
            {
                "id": f"dev-control-{name}",
                "path": path,
                "reference": "",
                "conversation": f"control-{name}",
                "variant": "non_speech",
            }
        )
    beam, prompted, vad = CONFIGS[config]
    adapter = FasterWhisperAdapter(
        read_env_file()["MAATUMITRA_ASR_MODEL_DIR"],
        "whisper-small-vaani-kannada",
        MODELS["whisper-small-vaani-kannada"]["revision"] + "+ct2-int8",
        beam_size=beam,
        cpu_threads=2,
        word_timestamps=True,
        initial_prompt=glossary() if prompted else None,
        vad_filter=vad,
    )
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    rows = []
    for i, entry in enumerate(entries, 1):
        destination = OUT / config / f"{entry['id']}.json"
        if destination.exists():
            transcript = json.loads(destination.read_text(encoding="utf-8"))
        else:
            transcript = adapter.transcribe(entry["path"], entry["id"], "tts")
            errors = validate_doc("transcript.v1", transcript)
            if errors:
                raise ValueError(str(errors[:3]))
            write_json(transcript, destination)
        recall = terms.recall(entry["reference"], transcript["text"])
        reference_terms, predicted_terms = (
            terms.extract(entry["reference"]),
            terms.extract(transcript["text"]),
        )
        row = {key: entry[key] for key in ("id", "conversation", "variant")}
        row.update(utterance_metrics(entry["reference"], transcript["text"]))
        row.update(
            {
                "config": config,
                "latency_ms": transcript["latency_ms"],
                "words": len(transcript["words"]),
                "timed_words": sum(w["start"] is not None for w in transcript["words"]),
                "confidence_words": sum(w["conf"] is not None for w in transcript["words"]),
                "nonempty_text": bool(transcript["text"].strip()),
            }
        )
        for category in CLASSES:
            row[f"{category}_hits"], row[f"{category}_n"] = recall[category]
            row[f"{category}_extra"] = sum(
                (Counter(predicted_terms[category]) - Counter(reference_terms[category])).values()
            )
        rows.append(row)
        print(f"DEV {config}: {i}/{len(entries)} ({entry['variant']})", flush=True)
    write_json({"settings": adapter.settings(), "rows": rows}, OUT / config / "metrics.json")
    summarise()


def summarise():
    summary, metrics = [], {}
    for config in CONFIGS:
        path = OUT / config / "metrics.json"
        if not path.exists():
            continue
        rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
        metrics[config] = rows
        for variant in ("clean", "white_snr10", "non_speech", "all_speech"):
            part = [
                r
                for r in rows
                if r["variant"] == variant
                or (variant == "all_speech" and r["variant"] != "non_speech")
            ]
            report = {
                "config": config,
                "variant": variant,
                "n": len(part),
                "cer": float(np.mean([r["cer"] for r in part if r["cer"] is not None]))
                if variant != "non_speech"
                else None,
                "latency_ms_median": float(np.median([r["latency_ms"] for r in part])),
                "timing_coverage": sum(r["timed_words"] for r in part)
                / max(1, sum(r["words"] for r in part)),
                "nonempty_outputs": sum(
                    bool(
                        json.loads((OUT / config / f"{r['id']}.json").read_text(encoding="utf-8"))[
                            "text"
                        ].strip()
                    )
                    for r in part
                ),
            }
            for category in CLASSES:
                hit, total = (
                    sum(r[f"{category}_hits"] for r in part),
                    sum(r[f"{category}_n"] for r in part),
                )
                report.update(
                    {
                        f"{category}_hits": hit,
                        f"{category}_n": total,
                        f"{category}_recall": hit / total if total else None,
                        f"{category}_extra": sum(r[f"{category}_extra"] for r in part),
                    }
                )
            summary.append(report)
    comparisons = []
    if "greedy" in metrics:
        for config in metrics.keys() - {"greedy"}:
            grouped = defaultdict(lambda: [[], []])
            for index, name in enumerate((config, "greedy")):
                for r in metrics[name]:
                    if r["cer"] is not None:
                        grouped[r["conversation"]][index].append(r["cer"])
            keys = sorted(grouped)
            comparisons.append(
                {
                    "candidate": config,
                    "baseline": "greedy",
                    "unit": "conversation (mean across paired clean/noise variants)",
                    **paired_bootstrap(
                        [float(np.mean(grouped[k][0])) for k in keys],
                        [float(np.mean(grouped[k][1])) for k in keys],
                        SEED,
                    ),
                }
            )
    write_json(
        {
            "scope": "DEV comparison; no held-out improvement claim",
            "summary": summary,
            "comparisons": comparisons,
        },
        OUT / "summary.json",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", choices=CONFIGS)
    args = parser.parse_args()
    run(args.config) if args.config else summarise()
