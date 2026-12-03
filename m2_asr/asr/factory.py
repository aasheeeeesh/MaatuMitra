"""Select a local, pinned recognizer for the authenticated audio pipeline."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .models import MODELS

SUPPORTED_MODELS = (
    "whisper-small-vaani-kannada",
    "indicconformer-kannada-int8",
    "vaani-fastconformer-kannada-int8",
    "whisper-kannada-medium-ct2",
)


def create_adapter(name: str, directory: str | Path):
    """Validate the selected checkpoint before loading a single model into memory."""
    if name not in SUPPORTED_MODELS:
        raise ValueError(f"Unsupported local recognizer: {name}")
    directory = Path(directory)
    model = MODELS[name]
    weights = directory / model.get("weights", "model.bin")
    if not weights.is_file():
        raise FileNotFoundError(f"Missing weights for {name}: {weights}")
    expected = dict(model.get("additional_sha256", {}))
    if model.get("sha256"):
        expected[weights.name] = model["sha256"]
    for filename, checksum in expected.items():
        with (directory / filename).open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != checksum:
            raise ValueError(f"Checkpoint hash mismatch for {name}: {filename}")
    if name == "indicconformer-kannada-int8":
        from .conformer import IndicConformerAdapter

        return IndicConformerAdapter(directory)
    if name == "vaani-fastconformer-kannada-int8":
        from .fastconformer import FastConformerAdapter

        return FastConformerAdapter(directory)
    from .whisper_ct2 import FasterWhisperAdapter

    revision = model["revision"]
    if name == "whisper-small-vaani-kannada":
        revision += "+ct2-int8"
    return FasterWhisperAdapter(
        directory,
        name,
        revision,
        beam_size=3,
        cpu_threads=2,
        word_timestamps=True,
        non_speech_guard=True,
    )
