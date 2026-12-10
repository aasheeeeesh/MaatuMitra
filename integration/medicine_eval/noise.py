"""Counterbalanced local decoding with a fixed stationary-noise estimate and two review modes."""

import argparse
import io
import json
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

from integration.experiment1 import DEFAULT_OUT, ROOT, digest, score
from integration.medicine_eval.benchmark import extract, identities, medicine_context, speech
from m7_eval.asr_metrics import load_terms


def suppress(wav):
    # Estimate each frequency's noise power from the quietest fifth of this recording.
    audio, sr = sf.read(io.BytesIO(wav), dtype="float32")
    assert sr == 16000 and audio.ndim == 1
    _, _, spectrum = signal.stft(audio, fs=sr, nperseg=400, noverlap=240)
    power = np.abs(spectrum) ** 2
    energy = power.mean(axis=0)
    quiet = power[:, energy <= np.quantile(energy, 0.2)]
    noise = quiet.mean(axis=1, keepdims=True)
    gain = np.maximum(0.2, 1 - noise / np.maximum(power, 1e-12))
    _, result = signal.istft(spectrum * gain, fs=sr, nperseg=400, noverlap=240)
    out = io.BytesIO()
    sf.write(out, result[: len(audio)], sr, format="WAV", subtype="PCM_16")
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["out", "model-dir", "audio-root", "sample-config"]:
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    ids = set(json.loads(args.sample_config.read_text())["sample_ids"])
    entries = [
        e
        for e in json.loads((DEFAULT_OUT / "input_manifest.json").read_text())["entries"]
        if e["conversation"] in ids
    ]
    assert len(entries) == 24 and len(ids) == 12
    model = speech.KannadaRecognizer(args.model_dir)
    for name, (kind, expected) in speech.FILES.items():
        assert model._digest(args.model_dir / name, kind) == expected
    model._load()
    assert model.decoder
    model.status = "ready"
    arms = ["baseline", "span", "combined", "denoised_combined"]
    (args.out / "configuration.json").write_text(
        json.dumps(
            dict(
                arms=arms,
                sample_ids=sorted(ids),
                window=400,
                hop=160,
                gain_floor=0.2,
                quiet_quantile=0.2,
                threads=model.threads,
            ),
            indent=2,
        )
    )
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    with (args.out / "predictions.jsonl").open("x") as log:
        for i, e in enumerate(entries):
            path = args.audio_root / e["audio_file"]
            assert digest(path) == e["audio_sha256"]
            ref = {
                m["drug"]
                for m in json.loads((ROOT / e["gold_file"]).read_text())["gold_record"][
                    "medications"
                ]
            }
            wav = path.read_bytes()
            order = i % len(arms)
            for arm in arms[order:] + arms[:order]:
                row = dict(
                    id=e["audio_id"],
                    cid=e["conversation"],
                    variant=e["variant"],
                    arm=arm,
                    duration_s=e["duration_s"],
                )
                model.medicine_mode = "span" if arm == "span" else "combined"
                start = time.perf_counter()
                try:
                    raw = model.transcribe(
                        suppress(wav) if arm == "denoised_combined" else wav,
                        medicine_context=arm != "baseline",
                    ).as_dict()
                    fields = extract.extract(raw["text"], "kn", raw["words"])
                    direct = {f["name"] for f in fields["fields"] if f["type"] == "medicine"}
                    review = medicine_context.combine(fields, raw["medicine_candidates"])
                    elapsed = time.perf_counter() - start
                    row.update(
                        seconds=elapsed,
                        text=raw["text"],
                        candidates=review,
                        counts=identities(ref, direct, review),
                        scores=score(e, raw["text"], terms),
                        status="completed",
                    )
                except Exception as exc:
                    row.update(
                        seconds=time.perf_counter() - start, error=repr(exc), status="failed"
                    )
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.flush()


if __name__ == "__main__":
    main()
