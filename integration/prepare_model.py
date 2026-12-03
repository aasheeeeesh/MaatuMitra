"""Download pinned safetensors and convert the Kannada model for local CPU inference."""

from __future__ import annotations

import argparse
from pathlib import Path


def main():
    from huggingface_hub import hf_hub_download

    from m2_asr.asr.models import MODELS, fetch
    from m2_asr.asr.whisper_ct2 import convert_hf_to_ct2

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if (args.out / "model.bin").is_file():
        print(f"Existing model: {args.out.resolve()}")
        return
    source = fetch("whisper-small-vaani-kannada", 1.1)
    tokenizer = hf_hub_download(
        MODELS["faster-whisper-small"]["repo"],
        "tokenizer.json",
        revision=MODELS["faster-whisper-small"]["revision"],
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    convert_hf_to_ct2(source, args.out, tokenizer)
    print(f"Converted model: {args.out.resolve()}")


if __name__ == "__main__":
    main()
