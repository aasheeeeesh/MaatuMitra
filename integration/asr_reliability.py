"""Compare pinned recognizers on DEV selection and disjoint DEV confirmation audio.

All inputs remain synthetic single-speaker script-intent references. No original
test split is read and no clinical/native-speaker reliability claim is supported.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
from collections import Counter
from pathlib import Path

import numpy as np

from contracts.validate import validate_doc
from integration.benchmark_v2 import plan as previous_selection
from integration.pipeline import fs_path, read_json, write_json
from integration.trace_examples import compare_fields
from m2_asr.asr.guard import DevGuard
from m2_asr.asr.models import MODELS
from m2_asr.asr.whisper_ct2 import FasterWhisperAdapter
from m3_extract.rules import extract
from m5_backend.app.config import read_env_file
from m7_eval.asr_metrics import CLASSES, levenshtein, load_terms, utterance_metrics
from m7_eval.stats import paired_bootstrap
from m7_eval.textnorm import compare_norm, strip_punct

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v4/asr_reliability"
SEED = 20261116
CONFIGS = {
    "baseline": ("whisper-small-vaani-kannada", 3, False),
    "medium_beam1": ("whisper-kannada-medium-ct2", 1, False),
    "medium_beam3": ("whisper-kannada-medium-ct2", 3, False),
    "medium_hotwords": ("whisper-kannada-medium-ct2", 3, True),
    "indic_ctc": ("indicconformer-kannada-int8", None, False),
    "vaani_tdt": ("vaani-fastconformer-kannada-int8", None, False),
}


def checksum(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def vocabulary() -> str:
    # One fixed domain list for every recording; no case/reference-specific prompts.
    names = {"amoxicillin", "azithromycin", "cefixime", "metronidazole", "paracetamol", "ibuprofen"}
    with (ROOT / "data/lexicon/drugs.csv").open(encoding="utf-8", newline="") as file:
        return ", ".join(
            row["kn_primary"] for row in csv.DictReader(file) if row["generic_en"] in names
        )


def make_plan() -> dict:
    dev = set((ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())
    rows = [
        json.loads(line)
        for line in (ROOT / "data/audio_index/tts_index.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    pool = sorted(
        {row["conv_id"] for row in rows if row["split"] == "dev" and row["voice"] == "mms_kan_base"}
    )
    screening = sorted({row["conv_id"] for row in previous_selection()})
    rng = random.Random(SEED)  # noqa: S311 (reproducible sample selection)
    confirmation = sorted(
        cid
        for category in "abcdefghi"
        for cid in rng.sample(
            [p for p in pool if p not in screening and p.split("-")[1][0] == category], 2
        )
    )
    assert not set(screening) & set(confirmation)
    assert (set(screening) | set(confirmation)) <= dev
    regenerated = {
        row["audio_id"]: row
        for row in json.loads(
            (ROOT / "results/v2/audio_regeneration.json").read_text(encoding="utf-8")
        )["rows"]
    }
    entries = []
    for phase, selected in (("selection", screening), ("confirmation", confirmation)):
        for row in rows:
            if (
                row["conv_id"] not in selected
                or row["voice"] != "mms_kan_base"
                or row["variant"] not in ("clean", "white_snr10")
            ):
                continue
            source = row
            if not (ROOT / source["file"]).is_file():
                source = regenerated[row["audio_id"]]
            path = ROOT / source["file"]
            DevGuard(ROOT).check(path)
            if checksum(path) != source["sha256"]:
                raise ValueError("Audio changed since its indexed generation")
            reference = ROOT / f"data/transcripts/gold/{row['conv_id']}__gold.json"
            entries.append(
                {
                    "id": row["audio_id"],
                    "conversation": row["conv_id"],
                    "phase": phase,
                    "variant": row["variant"],
                    "audio_file": path.relative_to(ROOT).as_posix(),
                    "audio_sha256": source["sha256"],
                    "reference_file": reference.relative_to(ROOT).as_posix(),
                    "reference_sha256": checksum(reference),
                    "original_audio_sha256": row["sha256"],
                }
            )
        for control in ("silence", "noise"):
            path = ROOT / f"results/v2/asr_dev/audio/control-{control}.wav"
            entries.append(
                {
                    "id": f"control-{control}",
                    "conversation": f"control-{control}",
                    "phase": phase,
                    "variant": "non_speech",
                    "audio_file": path.relative_to(ROOT).as_posix(),
                    "audio_sha256": checksum(path),
                    "reference_file": None,
                    "reference_sha256": None,
                }
            )
    return {
        "seed": SEED,
        "scope": "DEV only: model selection and disjoint internal confirmation; synthetic single TTS voice; no native audio validation",
        "selection_conversations": screening,
        "confirmation_conversations": confirmation,
        "configs": CONFIGS,
        "fixed_hotwords": vocabulary(),
        "models": {name: MODELS[name] for name, _, _ in CONFIGS.values()},
        "entries": sorted(entries, key=lambda row: (row["phase"], row["id"])),
    }


def candidate_dir(name: str, environ=None, env_file=None) -> Path:
    """Folder of a pinned candidate model. Weights live outside the repo;
    MAATUMITRA_ASR_CANDIDATE_DIR (environment, then .env) names their parent folder.
    Without it, the original workspace layout (<repo>/../runtime/models) is used."""
    environ = os.environ if environ is None else environ
    env_file = read_env_file() if env_file is None else env_file
    base = environ.get("MAATUMITRA_ASR_CANDIDATE_DIR") or env_file.get(
        "MAATUMITRA_ASR_CANDIDATE_DIR"
    )
    return (Path(base) if base else ROOT.parent / "runtime/models") / name


def adapter(config: str):
    name, beam, prompted = CONFIGS[config]
    if config == "baseline":
        directory = Path(read_env_file()["MAATUMITRA_ASR_MODEL_DIR"])
    else:
        directory = candidate_dir(name)
    if name == "indicconformer-kannada-int8":
        from m2_asr.asr.conformer import IndicConformerAdapter

        return IndicConformerAdapter(directory)
    if name == "vaani-fastconformer-kannada-int8":
        from m2_asr.asr.fastconformer import FastConformerAdapter

        return FastConformerAdapter(directory)
    return FasterWhisperAdapter(
        directory,
        name,
        MODELS[name]["revision"],
        beam_size=beam,
        cpu_threads=2,
        word_timestamps=True,
        non_speech_guard=True,
        hotwords=vocabulary() if prompted else None,
    )


def run(config: str, phase: str, out: Path = OUT):
    """Decode one config/phase. The plan is always the frozen OUT/plan.json; results,
    registrations and the summary go to `out` (a separate folder per machine keeps
    re-runs on other hardware from mixing with the original outputs)."""
    saved_plan = OUT / "plan.json"
    if not saved_plan.is_file():
        raise ValueError("Write the fixed plan with --plan before decoding")
    plan = json.loads(saved_plan.read_text(encoding="utf-8"))
    current_plan = json.loads(json.dumps(make_plan()))
    if any(plan[key] != current_plan[key] for key in ("seed", "entries", "fixed_hotwords")):
        raise ValueError(
            "Plan inputs changed; preserve the old experiment and create a new version"
        )
    recognizer = adapter(config)
    settings = recognizer.settings()
    registration = {
        "config": config,
        "settings": settings,
        "model": MODELS[CONFIGS[config][0]],
        "plan_sha256": checksum(saved_plan),
    }
    registration_file = out / "registrations" / f"{config}.json"
    if registration_file.exists():
        if json.loads(registration_file.read_text(encoding="utf-8")) != registration:
            raise ValueError("Registered model changed; create a new experiment")
    else:
        write_json(registration, registration_file)
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    entries = [row for row in plan["entries"] if row["phase"] == phase]
    for index, entry in enumerate(entries, 1):
        output = out / phase / config / f"{entry['id']}.json"
        if fs_path(output).is_file():
            previous = read_json(output)
            if previous["settings"] != settings or previous["input"] != entry:
                raise ValueError("Cached recognition has different inputs or settings")
            continue
        path = ROOT / entry["audio_file"]
        if checksum(path) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        transcript = recognizer.transcribe(path, entry["id"], "tts")
        result = evaluate(entry, transcript, terms)
        write_json({"input": entry, "config": config, "settings": settings, **result}, output)
        print(
            f"{phase} {config}: {index}/{len(entries)} {entry['id']} "
            f"CER={result['metrics']['cer']}",
            flush=True,
        )
    summarise(out)


def evaluate(entry: dict, transcript: dict, terms) -> dict:
    """Score one recognized transcript against its plan entry: text metrics, exact
    critical-term hits/extras, and the extracted record compared with gold.v2.
    Shared by every experiment runner so all of them use identical scoring."""
    if validate_doc("transcript.v1", transcript):
        raise ValueError("Invalid recognizer contract")
    reference = (
        json.loads((ROOT / entry["reference_file"]).read_text(encoding="utf-8"))["text"]
        if entry["reference_file"]
        else ""
    )
    metrics = utterance_metrics(reference, transcript["text"])
    rw, hw = (
        strip_punct(compare_norm(reference)).split(),
        strip_punct(compare_norm(transcript["text"])).split(),
    )
    metrics["word_edits_nopunct"] = levenshtein(rw, hw)
    metrics["ref_words_nopunct"] = len(rw)
    metrics["wer_nopunct"] = metrics["word_edits_nopunct"] / len(rw) if rw else None
    reference_terms, actual_terms = terms.extract(reference), terms.extract(transcript["text"])
    critical = {}
    for category, (hits, total) in terms.recall(reference, transcript["text"]).items():
        critical[category] = {
            "hits": hits,
            "reference_mentions": total,
            "extra": sum(
                (Counter(actual_terms[category]) - Counter(reference_terms[category])).values()
            ),
        }
    context = {"patient_ref": "synthetic-asr-benchmark", "encounter_type": "physician_consult"}
    record, log = extract(transcript, context)
    if validate_doc("record.v2", record, transcript_text=transcript["text"]):
        raise ValueError("Invalid extracted record")
    gold = (
        json.loads(
            (ROOT / f"data/gold_v2/{entry['conversation']}.json").read_text(encoding="utf-8")
        )["gold_record"]
        if entry["reference_file"]
        else None
    )
    return {
        "transcript": transcript,
        "reference_text": reference,
        "metrics": metrics,
        "critical": critical,
        "record": record,
        "extraction_log": log,
        "field_comparison": compare_fields(gold, record) if gold else [],
    }


def summarise(out: Path = OUT):
    reports = []
    results = {}
    for phase in ("selection", "confirmation"):
        for config in CONFIGS:
            files = sorted(fs_path(out / phase / config).glob("*.json"))
            if not files:
                continue
            rows = [json.loads(file.read_text(encoding="utf-8")) for file in files]
            results[phase, config] = rows
            for variant in ("all_speech", "clean", "white_snr10", "non_speech"):
                part = [
                    r
                    for r in rows
                    if r["input"]["variant"] == variant
                    or (variant == "all_speech" and r["input"]["variant"] != "non_speech")
                ]
                if not part:
                    continue
                totals = {
                    key: sum(r["metrics"][key] for r in part)
                    for key in (
                        "char_edits",
                        "ref_chars",
                        "word_edits",
                        "ref_words",
                        "word_edits_nopunct",
                        "ref_words_nopunct",
                    )
                }
                report = {
                    "phase": phase,
                    "config": config,
                    "variant": variant,
                    "n": len(part),
                    **totals,
                    "cer": totals["char_edits"] / totals["ref_chars"]
                    if totals["ref_chars"]
                    else None,
                    "wer": totals["word_edits"] / totals["ref_words"]
                    if totals["ref_words"]
                    else None,
                    "wer_nopunct": totals["word_edits_nopunct"] / totals["ref_words_nopunct"]
                    if totals["ref_words_nopunct"]
                    else None,
                    "macro_cer": float(np.mean([r["metrics"]["cer"] for r in part]))
                    if totals["ref_chars"]
                    else None,
                    "latency_ms_median": float(
                        np.median([r["transcript"]["latency_ms"] for r in part])
                    ),
                    "nonempty_outputs": sum(bool(r["transcript"]["text"].strip()) for r in part),
                }
                for category in CLASSES:
                    report[category] = {
                        key: sum(r["critical"][category][key] for r in part)
                        for key in ("hits", "reference_mentions", "extra")
                    }
                fields = [field for r in part for field in r["field_comparison"]]
                report["field_comparison"] = dict(Counter(row["comparison"] for row in fields))
                reports.append(report)
    comparisons = []
    for phase in ("selection", "confirmation"):
        baseline = {
            r["input"]["id"]: r
            for r in results.get((phase, "baseline"), [])
            if r["metrics"]["cer"] is not None
        }
        for config in CONFIGS.keys() - {"baseline"}:
            candidate = {
                r["input"]["id"]: r
                for r in results.get((phase, config), [])
                if r["metrics"]["cer"] is not None
            }
            if not baseline or baseline.keys() != candidate.keys():
                continue
            conversations = sorted({r["input"]["conversation"] for r in baseline.values()})
            values = []
            for table in (candidate, baseline):
                values.append(
                    [
                        float(
                            np.mean(
                                [
                                    r["metrics"]["cer"]
                                    for r in table.values()
                                    if r["input"]["conversation"] == cid
                                ]
                            )
                        )
                        for cid in conversations
                    ]
                )
            comparisons.append(
                {
                    "phase": phase,
                    "candidate": config,
                    "unit": "conversation, paired clean/noise average CER",
                    "n": len(conversations),
                    **paired_bootstrap(values[0], values[1], SEED),
                }
            )
    write_json(
        {
            "scope": "Synthetic DEV comparison, no native or clinical validation",
            "reports": reports,
            "comparisons": comparisons,
        },
        out / "summary.json",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--config", choices=CONFIGS)
    parser.add_argument("--phase", choices=("selection", "confirmation"), default="selection")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=OUT,
        help="results folder (repo-relative); the frozen plan is always read from "
        "results/v4/asr_reliability/plan.json",
    )
    args = parser.parse_args()
    out_dir = args.out_dir if args.out_dir.is_absolute() else ROOT / args.out_dir
    if args.plan:
        destination = OUT / "plan.json"
        if destination.exists():
            raise SystemExit("Plan already exists; it is never silently replaced")
        write_json(make_plan(), destination)
    elif args.config:
        run(args.config, args.phase, out_dir)
    else:
        summarise(out_dir)
