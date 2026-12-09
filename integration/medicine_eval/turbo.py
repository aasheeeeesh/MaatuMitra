"""Paired prompt ablation for the same pinned Whisper Turbo on the same recordings."""

import argparse
import csv
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

from integration.experiment1 import DEFAULT_OUT, ROOT, SMOKE_IDS, digest, score
from m7_eval.asr_metrics import load_terms

SEED = "maatumitra-turbo-20261209/"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("model-dir", "audio-root", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    source = json.loads((Path(__file__).with_name("checkpoints") / "turbo.json").read_text())
    for name, expected in source["sha256"].items():
        assert digest(args.model_dir / name) == expected, name
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    entries = json.loads((DEFAULT_OUT / "input_manifest.json").read_text())["entries"]
    sample = set()
    for family in sorted({r["family"] for r in entries}):
        ids = {r["conversation"] for r in entries if r["family"] == family}
        sample.add(min(ids, key=lambda cid: hashlib.sha256((SEED + cid).encode()).digest()))
    selected = sample | set(SMOKE_IDS)
    dev = set((ROOT / "data/splits/dev.txt").read_text().split())
    assert selected <= dev and not selected & set(
        (ROOT / "data/splits/test.txt").read_text().split()
    )
    with (ROOT / "data/lexicon/drugs.csv").open() as f:
        prompt = ", ".join(r["generic_en"] for r in csv.DictReader(f))
    model = WhisperModel(
        str(args.model_dir),
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        num_workers=1,
        local_files_only=True,
    )
    common = dict(
        language="kn",
        task="transcribe",
        beam_size=1,
        best_of=1,
        temperature=0,
        condition_on_previous_text=False,
        without_timestamps=True,
        max_new_tokens=192,
    )
    from faster_whisper.tokenizer import Tokenizer

    tokenizer = Tokenizer(model.hf_tokenizer, True, task="transcribe", language="kn")
    (args.out / "configuration.json").write_text(
        json.dumps(
            {
                "fixed_prompt": prompt,
                "sample_ids": sorted(sample),
                "smoke_ids": SMOKE_IDS,
                "prompt_token_count": len(tokenizer.encode(" " + prompt)),
                "settings": common,
                "cpu_threads": 4,
                "source": source,
            },
            indent=2,
        )
    )
    work = []
    for e in entries:
        if e["conversation"] in selected:
            path = args.audio_root / e["audio_file"]
            assert digest(path) == e["audio_sha256"]
            data, sr = sf.read(path, dtype="float32")
            work.append((e["audio_id"], data, sr, e))
    work += [
        ("silence", np.zeros(32000, dtype=np.float32), 16000, None),
        (
            "white-noise",
            np.random.default_rng(29).normal(0, 0.04, 32000).astype("float32"),
            16000,
            None,
        ),
    ]
    with (args.out / "predictions.jsonl").open("x") as log:
        for i, (key, audio, sr, e) in enumerate(work):
            assert sr == 16000
            # Counterbalance prompt order to reduce warm-start effects.
            conditions = [("unbiased", ""), ("formulary", prompt)]
            for mode, context in conditions[:: 1 if i % 2 == 0 else -1]:
                row = {
                    "id": key,
                    "arm": mode,
                    "duration_s": len(audio) / sr,
                    "primary_sample": bool(e and e["conversation"] in sample),
                }
                t = time.monotonic()
                try:
                    segments, _ = model.transcribe(audio, hotwords=context or None, **common)
                    text = " ".join(seg.text.strip() for seg in segments).strip()
                    row.update(text=text, seconds=time.monotonic() - t, status="completed")
                    if e:
                        row["scores"] = score(e, text, terms)
                except Exception as exc:
                    row.update(status="failed", error=repr(exc), seconds=time.monotonic() - t)
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.flush()
            print(key, flush=True)


if __name__ == "__main__":
    main()
