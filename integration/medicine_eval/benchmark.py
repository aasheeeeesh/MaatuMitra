"""Compare direct fields, spelling suggestions and contextual candidates on the same PCM."""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from integration.experiment1 import DEFAULT_OUT, ROOT, digest, score
from m7_eval.asr_metrics import load_terms

SERVER = ROOT / "voice_prototype/server"
sys.path.insert(0, str(SERVER))
import extract  # noqa: E402
import medicine_context  # noqa: E402
import speech  # noqa: E402


def identities(reference, direct, candidates):
    correct = reference & direct
    missing = reference - direct
    guesses = {c["drug"] for c in candidates} - direct
    return dict(
        reference=len(reference),
        direct=len(correct),
        false_direct=len(direct - reference),
        recovered=len(guesses & missing),
        false_suggestions=len(guesses - reference),
        missed=len(missing - guesses),
        reference_absent=int(not reference),
        false_on_absent=int(not reference and bool(guesses | direct)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["out", "audio-root", "model-dir"]:
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    entries = json.loads((DEFAULT_OUT / "input_manifest.json").read_text())["entries"]
    dev = set((ROOT / "data/splits/dev.txt").read_text().split())
    test = set((ROOT / "data/splits/test.txt").read_text().split())
    groups = {}
    for e in entries:
        assert e["conversation"] in dev - test
        for path, sha in [
            (args.audio_root / e["audio_file"], e["audio_sha256"]),
            (ROOT / e["gold_file"], e["gold_sha256"]),
            (ROOT / e["reference_file"], e["reference_sha256"]),
        ]:
            assert digest(path) == sha
        groups.setdefault(e["conversation"], []).append(e["variant"])
    assert len(groups) == 80 and all(sorted(v) == ["clean", "white_snr10"] for v in groups.values())
    assert len(entries) == len({e["audio_id"] for e in entries}) == 160
    assert len({e["family"] for e in entries}) == 12
    assert len({(e["conversation"], e["voice"]) for e in entries}) == 80
    (args.out / "manifest.json").write_text(json.dumps(entries, indent=2, ensure_ascii=False))
    model = speech.KannadaRecognizer(args.model_dir, threads=2)
    for name, (kind, expected) in speech.FILES.items():
        assert model._digest(args.model_dir / name, kind) == expected
    model._load()
    assert model.decoder
    model.status = "ready"
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    configs = {
        "ctc_beam": speech.BEAM,
        "context_beam": 64,
        "weight": 20,
        "threads": 2,
        "span_min": 78,
        "span_margin": 8,
        "aligned_min": 0.5,
        "lexicon": digest(SERVER / "packs/kn.json"),
        "files": {
            name: digest(SERVER / name)
            for name in ["medicine_context.py", "speech.py", "extract.py"]
        },
    }
    (args.out / "configuration.json").write_text(json.dumps(configs, indent=2))
    with (args.out / "predictions.jsonl").open("x") as log:
        for i, e in enumerate(entries):
            path = args.audio_root / e["audio_file"]
            item = {
                "id": e["audio_id"],
                "cid": e["conversation"],
                "variant": e["variant"],
                "duration_s": e["duration_s"],
            }
            try:
                t = time.monotonic()
                prediction = model.transcribe(path.read_bytes(), medicine_context=True).as_dict()
                out = extract.extract(prediction["text"], "kn", prediction["words"])
                elapsed = time.monotonic() - t
                reference = {
                    d["drug"]
                    for d in json.loads((ROOT / e["gold_file"]).read_text())["gold_record"][
                        "medications"
                    ]
                }
                direct = {f["name"] for f in out["fields"] if f["type"] == "medicine"}
                candidates = prediction["medicine_candidates"]
                arms = {
                    "direct": [],
                    "current": out["suggestions"],
                    "acoustic": medicine_context.combine(
                        out, [c for c in candidates if c["source"] == "acoustic_vocabulary"]
                    ),
                    "span": medicine_context.combine(
                        out, [c for c in candidates if c["source"] == "spoken_form"]
                    ),
                    "combined": medicine_context.combine(out, candidates),
                }
                scores = score(e, prediction["text"], terms)
                item.update(
                    status="completed",
                    raw=prediction,
                    reference=sorted(reference),
                    fields=out["fields"],
                    arms=arms,
                    counts={k: identities(reference, direct, v) for k, v in arms.items()},
                    scores=scores,
                    seconds=elapsed,
                )
            except Exception as exc:
                item.update(status="failed", error=repr(exc))
            log.write(json.dumps(item, ensure_ascii=False) + "\n")
            log.flush()
            if (i + 1) % 20 == 0:
                print(i + 1, "of", len(entries), flush=True)
    import io

    import soundfile as sf

    for key, a in [
        ("silence", np.zeros(32000)),
        ("noise", np.random.default_rng(29).normal(0, 0.04, 32000)),
    ]:
        wav = io.BytesIO()
        sf.write(wav, a, 16000, format="WAV", subtype="PCM_16")
        p = model.transcribe(wav.getvalue(), medicine_context=True).as_dict()
        (args.out / (key + ".json")).write_text(json.dumps(p, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
