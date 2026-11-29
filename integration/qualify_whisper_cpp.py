"""Measure a pinned whisper.cpp CPU build on the frozen development smoke recordings.

Process wall time includes model loading. This qualification deliberately retains
that timing distinction from the three persistent baseline adapters.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import signal
import statistics
import subprocess
import time
import traceback
from pathlib import Path

from contracts.validate import validate_doc
from integration.experiment1 import (
    ROOT,
    SMOKE_IDS,
    build_manifest,
    digest,
    read_json,
    save_new,
    score,
)
from m2_asr.asr.base import build_transcript
from m7_eval.asr_metrics import load_terms

RUNTIME = ROOT.parent / "runtime/whisper-cpp-qualification"


def parse_transcription(value):
    if value.get("params", {}).get("language") != "kn" or value.get("params", {}).get("translate"):
        raise ValueError("CLI did not execute Kannada transcription")
    if not str(value.get("model", {}).get("type", "")).startswith("large"):
        raise ValueError("Unexpected model identity")
    segments = value["transcription"]
    if not isinstance(segments, list) or any(not isinstance(s.get("text"), str) for s in segments):
        raise ValueError("Malformed CLI segments")
    text = " ".join(s["text"].strip() for s in segments).strip()
    if not text or not re.search(r"[\u0c80-\u0cff]", text):
        raise ValueError("Empty or unexpected-language smoke transcript")
    return text


def measured_decode(binary, weights, entry, destination, timeout):
    destination.mkdir()
    prefix = destination / "transcript"
    command = [
        "/usr/bin/time",
        "-l",
        "-o",
        str(destination / "resources.txt"),
        str(binary),
        "-m",
        str(weights),
        "-f",
        str(ROOT / entry["audio_file"]),
        "-l",
        "kn",
        "-ng",
        "-t",
        "2",
        "-p",
        "1",
        "-bs",
        "3",
        "-tp",
        "0",
        "-nf",
        "-mc",
        "0",
        "-oj",
        "-of",
        str(prefix),
    ]
    save_new(destination / "command.json", command)
    begin = time.perf_counter()
    with (
        (destination / "stdout.log").open("x", encoding="utf-8") as stdout,
        (destination / "stderr.log").open("x", encoding="utf-8") as stderr,
    ):
        process = subprocess.Popen(  # noqa: S603 — fixed CLI flags and local paths, no shell
            command, stdout=stdout, stderr=stderr, start_new_session=True
        )
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            save_new(
                destination / "process.json",
                {
                    "status": "timeout",
                    "exit_code": process.returncode,
                    "wall_s": time.perf_counter() - begin,
                },
            )
            raise
    elapsed = time.perf_counter() - begin
    resources = (destination / "resources.txt").read_text(encoding="utf-8")
    peak = re.search(r"(\d+)\s+maximum resident set size", resources)
    process_info = {
        "status": "completed" if code == 0 else "failed",
        "exit_code": code,
        "wall_s": elapsed,
        "peak_rss_bytes": int(peak[1]) if peak else None,
    }
    save_new(destination / "process.json", process_info)
    if code:
        raise RuntimeError(f"whisper-cli exited {code}; see retained stderr")
    stderr = (destination / "stderr.log").read_text(encoding="utf-8")
    if not re.search(r"use gpu\s*=\s*0", stderr):
        raise ValueError("CPU execution was not confirmed in CLI stderr")
    raw = read_json(prefix.with_suffix(".json"))
    return parse_transcription(raw), process_info


def summarize(destination, manifest, predictions, baseline):
    entries = {e["audio_id"]: e for e in manifest["entries"] if e["conversation"] in SMOKE_IDS}
    completed = [p for p in predictions if p["status"] == "completed"]
    expected_ids = set(entries)
    models = sorted({p["model"] for p in baseline + predictions})
    common_ids = expected_ids.copy()
    for model in models:
        common_ids &= {
            p["audio_id"]
            for p in baseline + completed
            if p["model"] == model and p["status"] == "completed"
        }
    rows = []
    for model in models:
        subset = [
            p for p in baseline + completed if p["model"] == model and p["audio_id"] in common_ids
        ]
        for variant in ("clean", "white_snr10"):
            group = [p for p in subset if p["variant"] == variant]
            for reference in ("original", "tts"):
                metrics = [p["scores"][reference] for p in group]
                counts = {
                    k: sum(m[k] for m in metrics)
                    for k in ("word_edits", "ref_words", "char_edits", "ref_chars")
                }
                drug = {
                    k: sum(m["terms"]["drug"][k] for m in metrics)
                    for k in (
                        "hits",
                        "missing",
                        "extra",
                        "reference_mentions",
                        "predicted_mentions",
                    )
                }
                negation_exact = sum(m["terms"]["negation"]["exact"] for m in metrics)
                rows.append(
                    {
                        "model": model,
                        "variant": variant,
                        "reference": reference,
                        "smoke_expected": sum(e["variant"] == variant for e in entries.values()),
                        "common_completed": len(group),
                        **counts,
                        "pooled_wer": counts["word_edits"] / counts["ref_words"]
                        if counts["ref_words"]
                        else None,
                        "pooled_cer": counts["char_edits"] / counts["ref_chars"]
                        if counts["ref_chars"]
                        else None,
                        **{"medicine_" + k: v for k, v in drug.items()},
                        "medicine_recall": drug["hits"] / drug["reference_mentions"]
                        if drug["reference_mentions"]
                        else None,
                        "medicine_precision": drug["hits"] / drug["predicted_mentions"]
                        if drug["predicted_mentions"]
                        else None,
                        "negation_exact_recordings": negation_exact,
                        "dose_hits": sum(
                            p["scores"]["annotated_fields"]["dose"]["hits"] for p in group
                        ),
                        "dose_supported": sum(
                            p["scores"]["annotated_fields"]["dose"]["supported"] for p in group
                        ),
                        "unit_hits": sum(
                            p["scores"]["annotated_fields"]["unit"]["hits"] for p in group
                        ),
                        "unit_supported": sum(
                            p["scores"]["annotated_fields"]["unit"]["supported"] for p in group
                        ),
                    }
                )
    with (destination / "comparison.csv").open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    missing = expected_ids - {p["audio_id"] for p in predictions}
    measured = [p["process"] for p in predictions if p.get("process")]
    save_new(
        destination / "status.json",
        {
            "expected": 4,
            "completed": len(completed),
            "failed_recordings": len(predictions) - len(completed),
            "missing_predictions": sorted(missing),
            "common_recordings": sorted(common_ids),
            "successful_cli_processes": sum(p["exit_code"] == 0 for p in measured),
            "cpu_smoke_passed": len(completed) == 4,
            "metal_qualified": False,
            "scope": "four already exposed synthetic development recordings; model execution qualification",
            "median_process_wall_s": statistics.median(p["wall_s"] for p in measured)
            if measured
            else None,
            "timing_scope": "one new CLI process per recording, including model loading; baseline latency excludes model loading",
            "max_child_peak_rss_bytes": max(
                (p["peak_rss_bytes"] or 0 for p in measured), default=0
            ),
        },
    )


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, default=RUNTIME)
    parser.add_argument("--timeout", type=float, default=900)
    args = parser.parse_args()
    destination = args.out.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    runtime = args.runtime.resolve()
    manifest = build_manifest()
    previous = ROOT / "results/experiment1_20261116_v2"
    if manifest != read_json(previous / "input_manifest.json"):
        raise ValueError("Experiment 1 input population changed")
    save_new(destination / "input_manifest.json", manifest)
    provenance = read_json(runtime / "provenance.json")
    binary = runtime / "build-cpu/bin/whisper-cli"
    weights = runtime / "ggml-large-v3-q5_0.bin"
    if digest(weights) != provenance["checkpoint"]["lfs"]["sha256"]:
        raise ValueError("Checkpoint hash mismatch")
    cache = (runtime / "build-cpu/CMakeCache.txt").read_text(encoding="utf-8")
    if "GGML_METAL:BOOL=OFF" not in cache or "GGML_ACCELERATE:BOOL=ON" not in cache:
        raise ValueError("CPU build configuration does not match")
    save_new(
        destination / "configuration.json",
        {
            "provenance": provenance,
            "binary_sha256": digest(binary),
            "build_cache_sha256": digest(runtime / "build-cpu/CMakeCache.txt"),
            "runner_sha256": digest(Path(__file__)),
            "scorer_sha256": digest(ROOT / "integration/experiment1.py"),
            "language": "kn",
            "threads": 2,
            "beam_size": 3,
            "vocabulary_bias": False,
            "batch_size": 1,
            "temperature": 0,
            "fallback": False,
            "text_context": 0,
            "non_speech_guard": True,
            "timing_includes_model_loading": True,
        },
    )
    from faster_whisper.audio import decode_audio
    from faster_whisper.vad import get_speech_timestamps

    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    predictions = []
    with (destination / "predictions.jsonl").open("x", encoding="utf-8") as file:
        for entry in manifest["entries"]:
            if entry["conversation"] not in SMOKE_IDS:
                continue
            row = {
                "model": "whisper_large_v3_q5_0_cpu",
                "status": "failed",
                **{k: entry[k] for k in ("audio_id", "conversation", "variant", "duration_s")},
            }
            try:
                if digest(ROOT / entry["audio_file"]) != entry["audio_sha256"]:
                    raise ValueError("Audio hash mismatch")
                if not get_speech_timestamps(
                    decode_audio(str(ROOT / entry["audio_file"]), sampling_rate=16000)
                ):
                    raise ValueError("Speech guard rejected this smoke recording")
                text, measurement = measured_decode(
                    binary, weights, entry, destination / entry["audio_id"], args.timeout
                )
                transcript = build_transcript(
                    entry["audio_id"],
                    "tts",
                    row["model"],
                    provenance["checkpoint_revision"],
                    text,
                    None,
                    entry["duration_s"],
                    "Apple M1 CPU, 2 threads, Q5_0",
                )
                if validate_doc("transcript.v1", transcript):
                    raise ValueError("Invalid transcript contract")
                row.update(
                    status="completed",
                    transcript=transcript,
                    process=measurement,
                    process_rtf=measurement["wall_s"] / entry["duration_s"],
                    scores=score(entry, text, terms),
                )
            except Exception as error:
                row.update(error=str(error), traceback=traceback.format_exc())
                process_file = destination / entry["audio_id"] / "process.json"
                if process_file.is_file():
                    row["process"] = read_json(process_file)
            predictions.append(row)
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            print(
                entry["audio_id"], row["status"], row.get("process", {}).get("wall_s"), flush=True
            )
    baseline = [
        json.loads(line)
        for line in (previous / "full/summary/predictions.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    summarize(destination, manifest, predictions, baseline)
    if any(p["status"] != "completed" for p in predictions):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
