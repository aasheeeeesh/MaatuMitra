"""Rebuild missing synthetic variants without changing the frozen v1 hashes.

Exact rebuilds fill their original path. Platform-dependent outputs get a new
v2 path and SHA-256; they are never substituted into the original benchmark.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from integration.pipeline import write_json
from m1_data.audio_build import VARIANTS, Item, render

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results/v2/audio_regeneration.json"


def main():
    rows = [
        json.loads(line)
        for line in (ROOT / "data/audio_index/tts_index.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    old = json.loads(REPORT.read_text(encoding="utf-8"))["rows"] if REPORT.exists() else []
    done = {row["audio_id"]: row for row in old}
    for previous in old:
        path = ROOT / previous["file"]
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != previous["sha256"]
        ):
            raise ValueError("A previously regenerated file is missing or changed")
    versions = {v.name: v for v in VARIANTS}
    missing = [r for r in rows if not (ROOT / r["file"]).exists() and r["audio_id"] not in done]
    needed = sum(r["bytes"] for r in missing)
    if shutil.disk_usage(ROOT).free < needed + 2 * 1024**3:
        raise RuntimeError("Need space for the regeneration plus a 2 GiB reserve")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is required")
    version = subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()[0]  # noqa: S603 (resolved local executable; fixed argv)
    for index, row in enumerate(missing, 1):
        if row["variant"] == "clean":
            raise ValueError("Missing original clean source cannot be silently resynthesized")
        destination = (
            ROOT
            / "data/audio/regenerated_v2"
            / row["split"]
            / row["voice"]
            / row["variant"]
            / f"{row['conv_id']}.wav"
        )
        render(
            ROOT,
            Item(row["conv_id"], row["split"], row["voice"], versions[row["variant"]]),
            destination,
        )
        sha = hashlib.sha256(destination.read_bytes()).hexdigest()
        exact = sha == row["sha256"]
        if exact:
            original_path = ROOT / row["file"]
            original_path.parent.mkdir(parents=True, exist_ok=True)
            destination.rename(original_path)
            destination = original_path
        done[row["audio_id"]] = {
            "audio_id": row["audio_id"],
            "variant": row["variant"],
            "split": row["split"],
            "file": destination.relative_to(ROOT).as_posix(),
            "sha256": sha,
            "original_sha256": row["sha256"],
            "exact_original_rebuild": exact,
            "bytes": destination.stat().st_size,
        }
        write_json(
            {
                "scope": "Synthetic DSP rebuild only; v1 index/test.lock unchanged; new hashes are v2 data, not substitutions in the original test",
                "ffmpeg": version,
                "rows": sorted(done.values(), key=lambda r: r["audio_id"]),
                "counts": {
                    "rebuilt": len(done),
                    "exact_original": sum(r["exact_original_rebuild"] for r in done.values()),
                    "versioned_v2": sum(not r["exact_original_rebuild"] for r in done.values()),
                },
            },
            REPORT,
        )
        if index % 100 == 0 or index == len(missing):
            print(f"Regenerated {index}/{len(missing)}", flush=True)


if __name__ == "__main__":
    main()
