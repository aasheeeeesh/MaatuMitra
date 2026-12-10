"""Run local, independent CPU qualification of Qwen3-ASR and Whisper Large-v3."""

import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from integration.experiment1 import DEFAULT_OUT, ROOT, SMOKE_IDS, digest, score
from m7_eval.asr_metrics import load_terms


def chunks(samples, rate):
    """Cut near the quietest 100 ms in the last two seconds of an eight-second window."""
    start = 0
    while len(samples) - start > 8 * rate:
        step = rate // 10
        possible = range(start + 6 * rate, start + 8 * rate, step)
        cut = min(possible, key=lambda k: np.mean(samples[k : k + step] ** 2)) + step // 2
        yield samples[start:cut]
        start = cut
    yield samples[start:]


def whisper(args, samples, rate, output, key):
    pieces = []
    for i, part in enumerate(chunks(samples, rate)):
        prefix = output / f"{key}-{i:02}"
        wav = prefix.with_suffix(".wav")
        sf.write(wav, part, rate, subtype="PCM_16")
        command = [
            str(args.whisper_cli),
            "-m",
            str(args.weights),
            "-f",
            str(wav),
            "-l",
            "kn",
            "-ng",
            "-t",
            "4",
            "-p",
            "1",
            "-bs",
            "1",
            "-bo",
            "1",
            "-tp",
            "0",
            "-nf",
            "-mc",
            "0",
            "-oj",
            "-of",
            str(prefix),
        ]
        result = subprocess.run(command, capture_output=True, timeout=240)  # noqa: S603
        prefix.with_suffix(".stderr").write_bytes(result.stderr)
        result.check_returncode()
        # No replacement or dropping of invalid bytes.
        data = json.loads(prefix.with_suffix(".json").read_text(encoding="utf-8"))
        pieces.extend(x["text"].strip() for x in data["transcription"])
    return " ".join(t for t in pieces if t)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["qwen", "large"])
    for name in ["audio-root", "out", "weights", "whisper-cli"]:
        parser.add_argument("--" + name, type=Path, required=name != "whisper-cli")
    parser.add_argument("--qwen-language", choices=("auto", "Kannada"), default="auto")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    manifest = json.loads((DEFAULT_OUT / "input_manifest.json").read_text())
    inputs = [e for e in manifest["entries"] if e["conversation"] in SMOKE_IDS]
    assert len(inputs) == 4
    start = time.monotonic()
    if args.engine == "qwen":
        import sherpa_onnx

        model_dir = args.weights
        files = [
            model_dir / n for n in ["conv_frontend.onnx", "encoder.int8.onnx", "decoder.int8.onnx"]
        ]
        files.extend(sorted((model_dir / "tokenizer").glob("*")))
        metadata = {
            "sha256": {p.name: digest(p) for p in files},
            "sherpa_onnx": sherpa_onnx.__version__,
            "num_threads": 3,
            "max_new_tokens": 192,
            "hotwords": "",
            "language": args.qwen_language,
            "sample_rate": 16000,
        }
        pinned = json.loads((Path(__file__).with_name("checkpoints") / "qwen.json").read_text())
        assert metadata["sha256"] == pinned["sha256"]
        metadata["release"] = pinned["release"]
        model = sherpa_onnx.OfflineRecognizer.from_qwen3_asr(
            conv_frontend=str(files[0]),
            encoder=str(files[1]),
            decoder=str(files[2]),
            tokenizer=str(model_dir / "tokenizer"),
            num_threads=3,
            max_new_tokens=192,
            feature_dim=128,
            temperature=1e-6,
            seed=42,
        )

        def decode(audio, rate, key):
            stream = model.create_stream()
            if args.qwen_language != "auto" and key != "french-runtime-control":
                stream.set_option("language", args.qwen_language)
            stream.accept_waveform(rate, audio)
            model.decode_stream(stream)
            return stream.result.text
    else:
        assert (
            digest(args.weights)
            == "d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1"
        )
        metadata = {
            "model_sha256": digest(args.weights),
            "cli_sha256": digest(args.whisper_cli),
            "threads": 4,
            "beam": 1,
            "best_of": 1,
            "language": "kn",
            "chunk_s": [6, 8],
            "GPU": False,
        }

        def decode(audio, rate, key):
            return whisper(args, audio, rate, args.out, key)

    metadata["initialization_and_hash_s"] = time.monotonic() - start
    (args.out / "configuration.json").write_text(json.dumps(metadata, indent=2))
    cases = []
    for e in inputs:
        path = args.audio_root / e["audio_file"]
        assert digest(path) == e["audio_sha256"]
        a, sr = sf.read(path, dtype="float32")
        cases.append((e["audio_id"], a, sr, e))
    if args.engine == "qwen":
        positive = args.weights / "test_wavs/fr1.wav"
        a, sr = sf.read(positive, dtype="float32")
        cases.insert(0, ("french-runtime-control", a, sr, None))
    cases.extend(
        [
            ("silence", np.zeros(32000, dtype=np.float32), 16000, None),
            (
                "white-noise",
                np.random.default_rng(29).normal(0, 0.04, 32000).astype("float32"),
                16000,
                None,
            ),
        ]
    )
    with (args.out / "predictions.jsonl").open("x") as log:
        for key, a, sr, e in cases:
            t = time.monotonic()
            row = {"id": key, "duration_s": len(a) / sr}
            try:
                transcript = decode(a, sr, key)
                row.update(text=transcript, seconds=time.monotonic() - t, status="completed")
                if e:
                    row["scores"] = score(e, transcript, terms)
                    row["reference_original"] = e["reference_original"]
                    row["reference_tts"] = e["reference_tts"]
                    row["audio_sha256"] = e["audio_sha256"]
            except Exception as exc:
                row.update(status="failed", error=repr(exc), seconds=time.monotonic() - t)
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
            print(key, row["status"], round(row["seconds"], 1), flush=True)


if __name__ == "__main__":
    main()
