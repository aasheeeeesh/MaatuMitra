"""Download only allowlisted inference files at a pinned revision; verify weight bytes."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from m2_asr.asr.models import MODELS, require_free

CANDIDATES = (
    "whisper-kannada-medium-ct2",
    "indicconformer-kannada-int8",
    "vaani-fastconformer-kannada-int8",
)


def prepare(name: str, destination: Path) -> Path:
    from huggingface_hub import snapshot_download

    if name not in CANDIDATES:
        raise ValueError("Unknown pinned candidate")
    model = MODELS[name]
    weights = destination / model["weights"]
    if not weights.is_file():
        require_free(0.9)
    snapshot_download(
        model["repo"],
        revision=model["revision"],
        allow_patterns=model["patterns"],
        local_dir=destination,
        token=False,
        max_workers=2,
    )
    with weights.open("rb") as file:
        checksum = hashlib.file_digest(file, "sha256").hexdigest()
    if checksum != model["sha256"]:
        raise ValueError("Candidate weights do not match the pinned SHA-256")
    for filename, expected in model.get("additional_sha256", {}).items():
        with (destination / filename).open("rb") as file:
            actual = hashlib.file_digest(file, "sha256").hexdigest()
        if actual != expected:
            raise ValueError("Candidate decoder does not match the pinned SHA-256")
    (destination / "provenance.json").write_text(
        json.dumps(
            {
                "repo": model["repo"],
                "revision": model["revision"],
                "weight": model["weights"],
                "sha256": checksum,
            },
            indent=2,
        )
        + "\n"
    )
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=CANDIDATES)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(prepare(args.name, args.out).resolve())
