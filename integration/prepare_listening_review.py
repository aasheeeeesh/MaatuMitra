"""Prepare a reproducible listening review of synthetic audio, without suggested answers."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

from integration.experiment1 import ROOT, build_manifest, save_new

SEED = 20261124
COLUMNS = [
    "reviewer_code",
    "clip_id",
    "audio_sha256",
    "heard_kannada_text",
    "medicine_mentions_as_heard",
    "negation_and_what_it_applies_to",
    "dose_and_unit_as_heard",
    "unclear_spans",
    "pronunciation_concerns",
    "review_seconds",
    "reviewer_notes",
]


def prepare(destination):
    manifest = build_manifest()
    families = defaultdict(list)
    for entry in manifest["entries"]:
        if entry["variant"] == "clean":
            families[entry["family"]].append(entry)
    rng = random.Random(SEED)  # noqa: S311 — reproducible sampling, no security use
    selected = [
        rng.choice(sorted(families[f], key=lambda e: e["audio_id"])) for f in sorted(families)
    ]
    rng.shuffle(selected)
    destination.mkdir(parents=True, exist_ok=False)
    packet = destination / "participant"
    packet.mkdir()
    rows, mapping = [], []
    for i, entry in enumerate(selected, 1):
        clip = f"clip-{i:02}"
        audio = packet / (clip + ".wav")
        shutil.copyfile(ROOT / entry["audio_file"], audio)
        with audio.open("rb") as source:
            checksum = hashlib.file_digest(source, "sha256").hexdigest()
        if checksum != entry["audio_sha256"]:
            raise ValueError("Copied audio checksum mismatch")
        rows.append({"clip_id": clip, "audio_sha256": checksum})
        mapping.append({"clip_id": clip, **entry})
    for reviewer in ("A", "B"):
        with (packet / f"reviewer-{reviewer}.csv").open(
            "x", newline="", encoding="utf-8-sig"
        ) as file:
            writer = csv.DictWriter(file, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    save_new(
        destination / "facilitator-key.json",
        {
            "seed": SEED,
            "selection": "one random clean development recording per family, before listening outcomes",
            "entries": mapping,
        },
    )
    with (destination / "adjudication.csv").open("x", newline="", encoding="utf-8-sig") as file:
        fields = [
            "clip_id",
            "adjudicator_code",
            "reviewer_a_complete",
            "reviewer_b_complete",
            "agreed_transcript",
            "unresolved_spans",
            "script_matches_audio",
            "tts_pronunciation_problem",
            "medicine_error_kind",
            "decision_reason",
        ]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows({"clip_id": r["clip_id"]} for r in rows)
    (packet / "START-HERE.txt").write_text(
        "MaatuMitra listening review\n\n"
        "These are 12 synthetic conversations, one from each development family.\n"
        "A fluent Kannada listener completes reviewer-A.csv. A second listener independently completes reviewer-B.csv.\n"
        "Use reviewer codes instead of names. Listen before looking at any reference text, model transcript, or another reviewer’s answer.\n"
        "Write exactly what you hear, including repetitions and unclear spans. Do not repair a drug name using medical expectations.\n"
        "Record medicines, negation and its target, and doses/units as heard. Flag pronunciation concerns separately.\n"
        "Time the review in seconds. Leave uncertain fields explicitly marked unclear. Save as UTF-8 CSV.\n"
        "An adjudicator compares the completed reviews and replays disputed passages. Retain unresolved disagreements.\n"
        "Completing this packet audits synthetic pronunciation and reference quality. It does not supply independent human-speaker recordings.\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "clips": len(rows),
                "families": len(families),
                "completed_human_reviews": 0,
                "participant_directory": str(packet.resolve()),
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--out", type=Path, required=True)
    prepare(parser.parse_args().out)
