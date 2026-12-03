"""One guarded held-out experiment: all text cases and 8 seeded synthetic speech cases.

Called only by make eval-test after access is logged. No thresholds are tuned here.
The ASR subset uses the held-out pitch-shifted voice, clean audio, one file/conversation.
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path

from contracts.validate import validate_doc
from integration.pipeline import write_json
from m7_eval.guard import SplitGuard, require_test_access
from m7_eval.report import git_hash

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261114
ASR_N = 8


def speech_subset(ids):
    return sorted(random.Random(SEED).sample(sorted(ids), min(ASR_N, len(ids))))  # noqa: S311


def main():
    require_test_access(ROOT, os.environ, git_hash(ROOT))
    guard = SplitGuard(ROOT, "test")
    ids = sorted(guard.ids)
    if os.environ.get("HELDOUT_RESUME_ASR") == "1":
        if not (ROOT / "results/m4_verify/test/e4/summary.json").is_file():
            raise RuntimeError("Cannot resume ASR without completed held-out verifier results")
        count = len(list((ROOT / "results/m3_extract/test/rules").glob("rules-*.json")))
        if count != len(ids):
            raise RuntimeError("Held-out text outputs incomplete")
        print("Infrastructure continuation: preserving completed text/verifier outputs", flush=True)
    else:
        # Materialise a test-only, provenance-preserving input folder for m4's guarded loader.
        inputs = ROOT / "results/m4_verify/test/gold_input"
        rules = ROOT / "results/m3_extract/test/rules"
        from m3_extract.rules import extract

        for cid in ids:
            g1 = guard.read_json(f"data/gold/{cid}.json")
            g2 = guard.read_json(f"data/gold_v2/{cid}.json")
            transcript = guard.read_json(f"data/transcripts/gold/{cid}__gold.json")
            rec, _ = extract(
                transcript,
                {key: g2["gold_record"][key] for key in ("patient_ref", "encounter_type")},
            )
            errors = validate_doc("record.v2", rec, transcript_text=transcript["text"])
            if errors:
                raise ValueError(f"invalid held-out output {cid}: {errors[:2]}")
            write_json(rec, rules / f"rules-{cid}.json")
            write_json(g1, inputs / f"{cid}.json")
        print(f"Held-out extraction: {len(ids)} records validated", flush=True)

        from m4_verify.config import default_config
        from m4_verify.evaluate import run_e4
        from m4_verify.lexicon import load_lexicon

        cfg = default_config()
        lexicon = load_lexicon(ROOT / "data/lexicon/drugs.csv")
        run_e4(inputs, lexicon, cfg, ROOT / "results/m4_verify/test", n_per_type=200, seed=SEED)
        print("Held-out verifier experiment completed (200 attempted mutations/type)", flush=True)

    from m2_asr.asr.models import MODELS, fetch
    from m2_asr.asr.whisper_ct2 import FasterWhisperAdapter
    from m5_backend.app.config import read_env_file

    chosen = speech_subset(ids)
    plan = {
        "seed": SEED,
        "conversation_ids": chosen,
        "variant": "clean",
        "voice": "mms_kan_pitch084",
        "cpu_threads": 2,
        "excluded": "noise/speed variants not run in this small held-out ASR subset",
        "label": "synthetic pitch-shifted voice; no independent human speaker",
    }
    write_json(plan, ROOT / "results/m2_asr/test_subset_plan.json")
    for name in ("faster-whisper-small", "whisper-small-vaani-kannada"):
        model = MODELS[name]
        directory = (
            fetch(name, 0.5)
            if name == "faster-whisper-small"
            else read_env_file()["MAATUMITRA_ASR_MODEL_DIR"]
        )
        revision = model["revision"] + ("+ct2-int8" if name != "faster-whisper-small" else "")
        adapter = FasterWhisperAdapter(directory, name, revision, cpu_threads=2)
        out = ROOT / "results/m2_asr" / name / "test/transcripts.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            raise RuntimeError(f"Refusing to overwrite held-out ASR run: {out}")
        with out.open("w", encoding="utf-8") as fh:
            for i, cid in enumerate(chosen, 1):
                audio_id = f"{cid}__mms_kan_pitch084__clean"
                path = ROOT / f"data/audio/tts/test/mms_kan_pitch084/clean/{cid}.wav"
                # Check the frozen hash before inference.
                import hashlib

                lock = dict(
                    line.split(maxsplit=1)[::-1]
                    for line in (ROOT / "data/splits/test.lock")
                    .read_text(encoding="utf-8")
                    .splitlines()
                    if line and not line.startswith("#")
                )
                expected = lock.get(path.relative_to(ROOT).as_posix())
                if expected is None or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                    raise ValueError(f"Frozen audio hash mismatch: {cid}")
                result = adapter.transcribe(path, audio_id, "tts")
                if validate_doc("transcript.v1", result):
                    raise ValueError("invalid ASR output")
                fh.write(json.dumps(result, ensure_ascii=False) + "\n")
                fh.flush()
                print(f"Held-out ASR {name}: {i}/{len(chosen)}", flush=True)
        del adapter
    write_json(
        {"n_text_records": len(ids), "asr_plan": plan, "test_files_opened": guard.opened},
        ROOT / "results/integration/heldout_run.json",
    )


if __name__ == "__main__":
    main()
