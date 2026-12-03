"""Trace selected synthetic DEV examples using saved, real ASR outputs.

Examples are chosen to illustrate successes and failures, not estimate accuracy.
No held-out files are read and no clinical validation is implied.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from contracts.validate import validate_doc
from integration.benchmark_v2 import CONFIGS, OUT, ROOT
from integration.pipeline import write_json
from m3_extract.rules import extract
from m4_verify.verifier import verify
from m7_eval.asr_metrics import load_terms, utterance_metrics

CASES = {
    "m1-a2-004": "Cough and fever retained",
    "m1-b3-000": "Medication entry lost despite low character error",
    "m1-d2-004": "Negation attaches to the wrong symptom",
    "m1-e5-008": "Drug and dose lost in the structured output",
}
VARIANTS = ("clean", "white_snr10")


def clinical_values(record: dict) -> dict:
    """Named clinical values only, excluding IDs, evidence offsets and metadata."""
    values = {}
    for symptom in record.get("symptoms", []):
        values[f"symptom: {symptom['name']}"] = symptom["present"]
    for medication in record.get("medications", []):
        name = medication["drug"]
        values[f"medication entry: {name}"] = "entry exists"
        for field in (
            "dose_value",
            "dose_unit",
            "frequency_per_day",
            "duration_days",
            "negated",
            "status",
        ):
            if medication.get(field) is not None:
                values[f"{name}.{field}"] = medication[field]
    return values


def compare_fields(gold: dict, predicted: dict) -> list[dict]:
    wanted, actual = clinical_values(gold), clinical_values(predicted)
    rows = []
    for key in sorted(wanted.keys() | actual.keys()):
        status = (
            "extra"
            if key not in wanted
            else "missing"
            if key not in actual
            else ("match" if wanted[key] == actual[key] else "different")
        )
        rows.append(
            {
                "field": key,
                "reference": wanted.get(key),
                "output": actual.get(key),
                "comparison": status,
            }
        )
    return rows


def trace(cid: str, config: str, variant: str) -> dict:
    if cid not in CASES or config not in CONFIGS or variant not in VARIANTS:
        raise ValueError("Choose one of the fixed DEV examples/settings")
    assert cid in set((ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())
    reference_path = ROOT / f"data/transcripts/gold/{cid}__gold.json"
    asr_path = OUT / config / f"{cid}__mms_kan_base__{variant}.json"
    gold_path = ROOT / f"data/gold_v2/{cid}.json"
    reference, transcript, gold = [
        json.loads(p.read_text(encoding="utf-8")) for p in (reference_path, asr_path, gold_path)
    ]
    meta = {key: gold["gold_record"][key] for key in ("patient_ref", "encounter_type")}
    record, extraction_log = extract(transcript, meta)
    reference_record, _ = extract(reference, meta)
    checks = {
        "transcript": validate_doc("transcript.v1", transcript),
        "record": validate_doc("record.v2", record, transcript_text=transcript["text"]),
    }
    if any(checks.values()):
        raise ValueError("Trace output failed a contract")
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    recall = terms.recall(reference["text"], transcript["text"])
    return {
        "case_id": cid,
        "description": CASES[cid],
        "config": config,
        "variant": variant,
        "selection": "Illustrative synthetic DEV example, not a random or held-out accuracy sample",
        "reference_type": "Synthetic script intent, without native audio verification",
        "source_files": {
            "reference": reference_path.relative_to(ROOT).as_posix(),
            "asr": asr_path.relative_to(ROOT).as_posix(),
            "gold_labels": gold_path.relative_to(ROOT).as_posix(),
        },
        "source_sha256": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (reference_path, asr_path, gold_path)
        },
        "reference_text": reference["text"],
        "transcript": transcript,
        "gold_record": gold["gold_record"],
        "record_from_reference": reference_record,
        "record": record,
        "extraction_log": extraction_log,
        "verdict": verify(record, transcript),
        "contracts": checks,
        "metrics": {
            **utterance_metrics(reference["text"], transcript["text"]),
            "critical_recall": {
                k: {"hits": v[0], "reference_mentions": v[1]} for k, v in recall.items()
            },
        },
        "field_comparison": compare_fields(gold["gold_record"], record),
    }


def audio_path(cid: str, variant: str) -> Path:
    paths = [
        ROOT / f"data/audio/tts/dev/mms_kan_base/{variant}/{cid}.wav",
        OUT / "audio" / variant / f"{cid}.wav",
    ]
    for p in paths:
        if p.is_file():
            return p
    raise FileNotFoundError(f"{paths[0]} (audio is git-ignored; rebuild it with `make data`)")


def export(destination: Path):
    index = []
    for cid, description in CASES.items():
        case_dir = destination / cid
        case_dir.mkdir(parents=True, exist_ok=True)
        for variant in VARIANTS:
            source = audio_path(cid, variant)
            shutil.copyfile(source, case_dir / f"{variant}.wav")
            for config in CONFIGS:
                output = trace(cid, config, variant)
                write_json(output, case_dir / f"{config}-{variant}.json")
                index.append(
                    {
                        "case_id": cid,
                        "description": description,
                        "config": config,
                        "variant": variant,
                        "cer": output["metrics"]["cer"],
                        "char_edits": output["metrics"]["char_edits"],
                        "reference_chars": output["metrics"]["ref_chars"],
                        "file": f"{cid}/{config}-{variant}.json",
                    }
                )
        output = trace(cid, "beam3", "clean")
        (case_dir / "reference.txt").write_text(output["reference_text"] + "\n")
    write_json(
        {
            "scope": "Illustrative DEV traces using saved real recognition outputs; no new held-out benchmark",
            "rows": index,
        },
        destination / "index.json",
    )
    print(f"Exported {len(index)} traces across {len(CASES)} DEV examples")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    export(parser.parse_args().output_dir)
