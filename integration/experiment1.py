"""Independent DEV ASR experiment. Full inference requires reviewed smoke evidence."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import platform
import subprocess
import sys
import time
import traceback
import wave
from collections import Counter, defaultdict
from importlib.metadata import version
from pathlib import Path

import numpy as np

from contracts.validate import validate_doc
from m2_asr.asr.models import MODELS
from m7_eval.asr_metrics import levenshtein, load_terms, utterance_metrics
from m7_eval.textnorm import compare_norm, strip_punct, tokens

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "results/experiment1_20261116_v2"
MODEL_IDS = {
    "vaani_whisper_small": "whisper-small-vaani-kannada",
    "indicconformer_ctc_int8": "indicconformer-kannada-int8",
    "vaani_fastconformer_tdt_int8": "vaani-fastconformer-kannada-int8",
}
VARIANTS = ("clean", "white_snr10")
SMOKE_IDS = ("m1-b3-000", "m1-e5-008")


def digest(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")


def validate_pairs(rows, dev):
    pairs = defaultdict(dict)
    audio_ids = set()
    for row in rows:
        cid = row["conv_id"]
        variant = row["variant"]
        if row["split"] != "dev" or cid not in dev or row["voice"] != "mms_kan_base":
            raise ValueError("Unexpected split, conversation or voice")
        if variant not in VARIANTS or variant in pairs[cid] or row["audio_id"] in audio_ids:
            raise ValueError("Duplicate or unexpected recording")
        pairs[cid][variant] = row
        audio_ids.add(row["audio_id"])
    if len(pairs) != 80 or any(set(pair) != set(VARIANTS) for pair in pairs.values()):
        raise ValueError("Expected exactly 80 conversations with complete clean/noisy pairs")
    return pairs


def build_manifest():
    dev_path = ROOT / "data/splits/dev.txt"
    dev = set(dev_path.read_text(encoding="utf-8").split())
    index_path = ROOT / "data/audio_index/tts_index.jsonl"
    rows = [json.loads(line) for line in index_path.read_text(encoding="utf-8").splitlines()]
    rows = [
        r
        for r in rows
        if r["split"] == "dev" and r["voice"] == "mms_kan_base" and r["variant"] in VARIANTS
    ]
    pairs = validate_pairs(rows, dev)
    entries = []
    for cid, pair in sorted(pairs.items()):
        ref = ROOT / f"data/transcripts/gold/{cid}__gold.json"
        gold = ROOT / f"data/gold_v2/{cid}.json"
        original = read_json(ref)["text"]
        labels = read_json(gold)
        if labels["conversation_id"] != cid:
            raise ValueError("Structured labels belong to another conversation")
        for variant in VARIANTS:
            row = pair[variant]
            path = (ROOT / row["file"]).resolve()
            expected = (ROOT / "data/audio/tts/dev/mms_kan_base" / variant / f"{cid}.wav").resolve()
            if path != expected or digest(path) != row["sha256"]:
                raise ValueError(f"Unexpected path or audio hash: {cid} {variant}")
            if Path(row["clean_file"]).as_posix() != pair["clean"]["file"]:
                raise ValueError("Incorrect clean parent")
            if variant == "white_snr10" and (row["noise_type"] != "white" or row["snr_db"] != 10):
                raise ValueError("Incorrect noisy condition")
            if row.get("tts_input") != pair["clean"].get("tts_input"):
                raise ValueError("Clean/noisy TTS inputs differ")
            with wave.open(str(path)) as wav:
                duration = wav.getnframes() / wav.getframerate()
            tts = row.get("tts_input")
            entries.append(
                {
                    "audio_id": row["audio_id"],
                    "conversation": cid,
                    "family": labels["template_family_id"],
                    "variant": variant,
                    "voice": row["voice"],
                    "audio_file": row["file"],
                    "audio_sha256": row["sha256"],
                    "duration_s": duration,
                    "reference_file": str(ref.relative_to(ROOT)),
                    "reference_sha256": digest(ref),
                    "gold_file": str(gold.relative_to(ROOT)),
                    "gold_sha256": digest(gold),
                    "reference_original": original,
                    "reference_tts": " ".join(tts) if isinstance(tts, list) and tts else None,
                    "tts_input": tts,
                }
            )
    families = {e["family"] for e in entries}
    if len(dev) != 328 or len(families) != 12:
        raise ValueError("Development inventory changed")
    return {
        "schema_version": 1,
        "population": "80/328 synthetic DEV conversations, 12 families",
        "dev_sha256": digest(dev_path),
        "index_sha256": digest(index_path),
        "lexicon_sha256": digest(ROOT / "data/lexicon/drugs.csv"),
        "scoring_config_sha256": digest(ROOT / "m7_eval/configs/critical_terms.yaml"),
        "negation_table_sha256": digest(ROOT / ".claude/skills/kannada-nlp/negation_table.yaml"),
        "smoke_conversations": list(SMOKE_IDS),
        "entries": entries,
    }


def model_directory(model):
    return (
        ROOT.parent
        / "runtime/models"
        / ("vaani-ct2" if model == "vaani_whisper_small" else MODEL_IDS[model])
    )


def model_metadata(model):
    directory = model_directory(model)
    if not directory.is_dir():
        raise FileNotFoundError(directory)
    files = {
        str(p.relative_to(directory)): {"sha256": digest(p), "bytes": p.stat().st_size}
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }
    registry = MODELS[MODEL_IDS[model]]
    for name, expected in {
        registry.get("weights", "model.bin"): registry.get("sha256"),
        **registry.get("additional_sha256", {}),
    }.items():
        if expected and files[name]["sha256"] != expected:
            raise ValueError("Checkpoint hash mismatch")
    packages = ["faster-whisper", "ctranslate2", "sherpa-onnx", "onnx-asr", "onnxruntime", "numpy"]
    sources = [
        "integration/experiment1.py",
        "m7_eval/asr_metrics.py",
        "m7_eval/textnorm.py",
        "m2_asr/asr/base.py",
        "m2_asr/asr/whisper_ct2.py",
        "m2_asr/asr/conformer.py",
        "m2_asr/asr/fastconformer.py",
        "m2_asr/asr/models.py",
    ]
    return {
        "model": model,
        "registry": registry,
        "directory": str(directory),
        "files": files,
        "packages": {p: version(p) for p in packages},
        "python": platform.python_version(),
        "machine": platform.machine(),
        "source_hashes": {p: digest(ROOT / p) for p in sources},
        "batch_size": 1,
        "vocabulary_bias": False,
    }


def adapter(model):
    directory = model_directory(model)
    if model == "indicconformer_ctc_int8":
        from m2_asr.asr.conformer import IndicConformerAdapter

        return IndicConformerAdapter(directory)
    if model == "vaani_fastconformer_tdt_int8":
        from m2_asr.asr.fastconformer import FastConformerAdapter

        return FastConformerAdapter(directory)
    from m2_asr.asr.whisper_ct2 import FasterWhisperAdapter

    name = MODEL_IDS[model]
    return FasterWhisperAdapter(
        directory,
        name,
        MODELS[name]["revision"],
        beam_size=3,
        cpu_threads=2,
        word_timestamps=True,
        non_speech_guard=True,
    )


def counted_score(reference, hypothesis):
    r, h = Counter(reference), Counter(hypothesis)
    hits = sum((r & h).values())
    missing = sum((r - h).values())
    extra = sum((h - r).values())
    return {
        "hits": hits,
        "missing": missing,
        "extra": extra,
        "reference_mentions": sum(r.values()),
        "predicted_mentions": sum(h.values()),
        "exact": int(r == h),
    }


def contains_span(text, span):
    wanted, actual = tokens(span), tokens(text)
    return bool(wanted) and any(
        actual[i : i + len(wanted)] == wanted for i in range(len(actual) - len(wanted) + 1)
    )


def score(entry, hypothesis, terms):
    scores = {}
    for condition, reference in [
        ("original", entry["reference_original"]),
        ("tts", entry["reference_tts"]),
    ]:
        if reference is None:
            continue
        metrics = utterance_metrics(reference, hypothesis)
        r, h = (
            strip_punct(compare_norm(reference)).split(),
            strip_punct(compare_norm(hypothesis)).split(),
        )
        metrics.update(word_edits_nopunct=levenshtein(r, h), ref_words_nopunct=len(r))
        rt, ht = terms.extract(reference), terms.extract(hypothesis)
        metrics["terms"] = {key: counted_score(rt[key], ht[key]) for key in rt}
        scores[condition] = metrics
    # Conservative transcription proxy on explicitly annotated medication field spans.
    # Does not infer clinical doses, normalize drug units, or associate a value with a drug.
    gold = read_json(ROOT / entry["gold_file"])["gold_record"]
    spans = {"dose": [], "unit": []}
    for medication in gold["medications"]:
        fields = medication.get("gold_field_spans") or {}
        for key, category in [("dose_value", "dose"), ("dose_unit", "unit")]:
            span = fields.get(key)
            if medication.get(key) is not None and span and span.get("span_text"):
                spans[category].append(span["span_text"])
            elif medication.get(key) is not None:
                value = str(medication[key])
                if isinstance(medication[key], float) and medication[key].is_integer():
                    value = str(int(medication[key]))
                if contains_span(entry["reference_original"], value):
                    spans[category].append(value)
    scores["annotated_fields"] = {
        key: {
            "supported": len(values),
            "hits": sum(contains_span(hypothesis, v) for v in values),
            "reference_spans": values,
        }
        for key, values in spans.items()
    }
    return scores


def worker(out, phase, model):
    manifest = read_json(out / "input_manifest.json")
    if manifest != build_manifest():
        raise ValueError("Frozen inputs changed")
    destination = out / phase / model
    destination.mkdir(parents=True, exist_ok=False)
    try:
        save_new(destination / "checkpoint.json", model_metadata(model))
        for source in (
            "integration/experiment1.py",
            "m7_eval/asr_metrics.py",
            "m7_eval/textnorm.py",
        ):
            snapshot = destination / "source" / source
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            with snapshot.open("xb") as target:
                target.write((ROOT / source).read_bytes())
        entries = [
            e for e in manifest["entries"] if phase == "full" or e["conversation"] in SMOKE_IDS
        ]
        terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
        started = time.perf_counter()
        recognizer = adapter(model)
        settings = recognizer.settings()
        save_new(
            destination / "configuration.json",
            {"settings": settings, "model_load_s": time.perf_counter() - started},
        )
        if settings.get("hotwords") or settings.get("initial_prompt"):
            raise ValueError("Experiment 1 requires vocabulary disabled")
        save_new(destination / "startup_ready.json", {"model": model, "settings": settings})
    except Exception as error:
        save_new(
            destination / "startup_failure.json",
            {
                "model": model,
                "error": f"{type(error).__name__}: {error}",
                "traceback": traceback.format_exc(),
            },
        )
        raise
    with (destination / "predictions.jsonl").open("x", encoding="utf-8") as file:
        for entry in entries:
            result = {
                "model": model,
                "phase": phase,
                "audio_id": entry["audio_id"],
                "conversation": entry["conversation"],
                "family": entry["family"],
                "variant": entry["variant"],
                "duration_s": entry["duration_s"],
                "settings": settings,
                "status": "failed",
            }
            try:
                path = ROOT / entry["audio_file"]
                if digest(path) != entry["audio_sha256"]:
                    raise ValueError("Audio hash changed")
                start = time.perf_counter()
                transcript = recognizer.transcribe(path, entry["audio_id"], "tts")
                elapsed = time.perf_counter() - start
                if validate_doc("transcript.v1", transcript):
                    raise ValueError("Invalid transcript schema")
                result.update(
                    status="completed",
                    transcript=transcript,
                    latency_s=elapsed,
                    real_time_factor=elapsed / entry["duration_s"],
                    scores=score(entry, transcript["text"], terms),
                )
            except Exception as error:
                result["error"] = f"{type(error).__name__}: {error}"
                result["traceback"] = traceback.format_exc()
            file.write(json.dumps(result, ensure_ascii=False) + "\n")
            file.flush()
            print(model, entry["audio_id"], result["status"], flush=True)
    save_new(destination / "completion.json", {"attempted": len(entries)})


def execute_model(out, phase, model):
    logs = out / phase / "execution" / model
    logs.mkdir(parents=True, exist_ok=False)
    command = [
        sys.executable,
        "-B",
        "-m",
        "integration.experiment1",
        "worker",
        "--out",
        str(out),
        "--phase",
        phase,
        "--model",
        model,
    ]
    started = time.perf_counter()
    launch_traceback = None
    with (
        (logs / "stdout.log").open("x", encoding="utf-8") as stdout,
        (logs / "stderr.log").open("x", encoding="utf-8") as stderr,
    ):
        try:
            process = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=False)  # noqa: S603 -- fixed local module
            exit_code = process.returncode
        except OSError:
            exit_code = None
            launch_traceback = traceback.format_exc()
            stderr.write(launch_traceback)
    ready = (out / phase / model / "startup_ready.json").exists()
    failed = exit_code != 0
    evidence = {
        "model": model,
        "command": command,
        "exit_code": exit_code,
        "startup_ready": ready,
        "startup_failed": failed and not ready,
        "worker_failed_after_startup": failed and ready,
        "elapsed_s": time.perf_counter() - started,
        "stdout_file": str((logs / "stdout.log").relative_to(out)),
        "stderr_file": str((logs / "stderr.log").relative_to(out)),
        "stderr": (logs / "stderr.log").read_text(errors="replace"),
        "launch_traceback": launch_traceback,
    }
    save_new(logs / "process.json", evidence)
    print(model, "worker exit", exit_code, flush=True)
    return evidence


def csv_file(path, rows, fields):
    with path.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def ratio(a, b):
    return a / b if b else None


def summarize(out, phase):
    destination = out / phase / "summary"
    destination.mkdir(parents=True, exist_ok=False)
    manifest = read_json(out / "input_manifest.json")
    expected_entries = [
        e for e in manifest["entries"] if phase == "full" or e["conversation"] in SMOKE_IDS
    ]
    rows, failures, missing, startups, coverage, all_predictions = [], [], [], [], [], []
    expected_ids = {e["audio_id"] for e in expected_entries}
    for model in MODEL_IDS:
        path = out / phase / model / "predictions.jsonl"
        results = (
            [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            if path.exists()
            else []
        )
        by_id = {r["audio_id"]: r for r in results}
        if len(by_id) != len(results) or not set(by_id) <= expected_ids:
            raise ValueError("Duplicate or unexpected predictions")
        if any(r["model"] != model or r["status"] not in ("completed", "failed") for r in results):
            raise ValueError("Unexpected prediction identity or status")
        all_predictions.extend(results)
        process_path = out / phase / "execution" / model / "process.json"
        process = read_json(process_path) if process_path.exists() else {}
        if process.get("startup_failed"):
            detail_path = out / phase / model / "startup_failure.json"
            detail = read_json(detail_path) if detail_path.exists() else {}
            startups.append(
                {
                    "model": model,
                    "exit_code": process["exit_code"],
                    "error": detail.get("error", "Worker exited before startup-ready marker"),
                    "traceback": detail.get("traceback")
                    or process.get("launch_traceback")
                    or process["stderr"],
                    "stderr_file": process["stderr_file"],
                    "stderr": process["stderr"],
                }
            )
        completed_count = failed_count = missing_count = 0
        for entry in expected_entries:
            result = by_id.get(entry["audio_id"])
            if result is None:
                missing_count += 1
                missing.append(
                    {
                        "model": model,
                        "audio_id": entry["audio_id"],
                        "reason": "startup failure"
                        if process.get("startup_failed")
                        else "prediction absent",
                    }
                )
            elif result["status"] == "completed":
                completed_count += 1
                rows.append(result)
            else:
                failed_count += 1
                failures.append(
                    {
                        "model": model,
                        "audio_id": entry["audio_id"],
                        "error": result.get("error", "recording failed"),
                        "traceback": result.get("traceback", ""),
                    }
                )
        coverage.append(
            {
                "model": model,
                "expected": len(expected_entries),
                "completed": completed_count,
                "failed_recordings": failed_count,
                "missing_predictions": missing_count,
                "startup_failures": int(process.get("startup_failed", False)),
                "worker_failures_after_startup": int(
                    process.get("worker_failed_after_startup", False)
                ),
                "exit_code": process.get("exit_code"),
            }
        )
    with (destination / "predictions.jsonl").open("x", encoding="utf-8") as file:
        for row in all_predictions:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    csv_file(destination / "coverage_by_model.csv", coverage, list(coverage[0]))
    csv_file(destination / "missing_predictions.csv", missing, ["model", "audio_id", "reason"])
    csv_file(
        destination / "startup_failures.csv",
        startups,
        ["model", "exit_code", "error", "traceback", "stderr_file", "stderr"],
    )
    metrics, medicine = [], []
    for model, variant, reference in itertools.product(MODEL_IDS, VARIANTS, ("original", "tts")):
        part = [
            r
            for r in rows
            if r["model"] == model and r["variant"] == variant and reference in r["scores"]
        ]
        scores = [r["scores"][reference] for r in part]
        totals = {
            k: sum(s[k] for s in scores)
            for k in [
                "word_edits",
                "ref_words",
                "char_edits",
                "ref_chars",
                "word_edits_nopunct",
                "ref_words_nopunct",
            ]
        }
        record = {
            "model": model,
            "variant": variant,
            "reference": reference,
            "completed": len(part),
            "expected": len(expected_entries) // 2,
            **totals,
            "pooled_wer": ratio(totals["word_edits"], totals["ref_words"]),
            "pooled_cer": ratio(totals["char_edits"], totals["ref_chars"]),
            "punctuation_stripped_wer": ratio(
                totals["word_edits_nopunct"], totals["ref_words_nopunct"]
            ),
        }
        for key in ("wer", "cer"):
            values = [s[key] for s in scores if s[key] is not None]
            record["mean_" + key] = float(np.mean(values)) if values else None
        record["mean_latency_s"] = float(np.mean([r["latency_s"] for r in part])) if part else None
        record["corpus_rtf"] = ratio(
            sum(r["latency_s"] for r in part), sum(r["duration_s"] for r in part)
        )
        for category in ("drug", "negation", "number", "unit"):
            count = {
                k: sum(s["terms"][category][k] for s in scores)
                for k in (
                    "hits",
                    "missing",
                    "extra",
                    "reference_mentions",
                    "predicted_mentions",
                    "exact",
                )
            }
            count.update(
                precision=ratio(count["hits"], count["predicted_mentions"]),
                recall=ratio(count["hits"], count["reference_mentions"]),
                exact_recording_accuracy=ratio(count["exact"], len(part)),
            )
            if category == "drug":
                medicine.append(
                    {"model": model, "variant": variant, "reference": reference, **count}
                )
            else:
                record.update({category + "_" + k: v for k, v in count.items()})
        for category in ("dose", "unit"):
            hit = sum(r["scores"]["annotated_fields"][category]["hits"] for r in part)
            support = sum(r["scores"]["annotated_fields"][category]["supported"] for r in part)
            record.update(
                {
                    category + "_span_hits": hit,
                    category + "_span_supported": support,
                    category + "_span_accuracy": ratio(hit, support),
                }
            )
        metrics.append(record)
    csv_file(destination / "metrics_by_model.csv", metrics, list(metrics[0]))
    csv_file(destination / "medicine_metrics.csv", medicine, list(medicine[0]))
    csv_file(
        destination / "failed_recordings.csv", failures, ["model", "audio_id", "error", "traceback"]
    )
    per = []
    for row in rows:
        for reference in ("original", "tts"):
            if reference in row["scores"]:
                s = row["scores"][reference]
                per.append(
                    {
                        k: row[k]
                        for k in (
                            "model",
                            "conversation",
                            "family",
                            "audio_id",
                            "variant",
                            "latency_s",
                            "real_time_factor",
                        )
                    }
                    | {
                        "reference": reference,
                        "wer": s["wer"],
                        "cer": s["cer"],
                        "drug_hits": s["terms"]["drug"]["hits"],
                        "drug_missing": s["terms"]["drug"]["missing"],
                        "drug_extra": s["terms"]["drug"]["extra"],
                    }
                )
    csv_file(
        destination / "per_conversation_results.csv",
        per,
        list(per[0]) if per else ["model", "conversation", "audio_id", "reference", "wer", "cer"],
    )
    # Intersection requires both conditions complete for every model. Pair and bootstrap conversations.
    complete = {
        m: {
            r["conversation"]
            for r in rows
            if r["model"] == m
            and sum(x["conversation"] == r["conversation"] and x["model"] == m for x in rows) == 2
        }
        for m in MODEL_IDS
    }
    common = set.intersection(*complete.values())
    lookup = {
        (r["model"], r["conversation"], r["variant"], ref): r["scores"][ref]
        for r in rows
        for ref in ("original", "tts")
        if ref in r["scores"]
    }
    differences = []
    for reference, metric in itertools.product(("original", "tts"), ("wer", "cer")):
        for first, second in itertools.combinations(MODEL_IDS, 2):
            for variant in (*VARIANTS, "both"):
                variants = VARIANTS if variant == "both" else (variant,)
                values = [
                    float(
                        np.mean(
                            [
                                lookup[second, cid, v, reference][metric]
                                - lookup[first, cid, v, reference][metric]
                                for v in variants
                            ]
                        )
                    )
                    for cid in sorted(common)
                    if all(
                        (m, cid, v, reference) in lookup for m in (first, second) for v in variants
                    )
                ]
                differences.append(bootstrap_row(first, second, variant, reference, metric, values))
    save_new(
        destination / "paired_comparisons.json",
        {"common_conversations": sorted(common), "comparisons": differences},
    )
    noise_rows = []
    for model, reference, metric in itertools.product(
        MODEL_IDS, ("original", "tts"), ("wer", "cer")
    ):
        values = [
            lookup[model, cid, "white_snr10", reference][metric]
            - lookup[model, cid, "clean", reference][metric]
            for cid in sorted(common)
            if all((model, cid, v, reference) in lookup for v in VARIANTS)
        ]
        noise_rows.append(
            bootstrap_row(model, model, "noisy_minus_clean", reference, metric, values)
        )
    csv_file(destination / "clean_vs_noisy.csv", noise_rows, list(noise_rows[0]))
    reference_rows = []
    for row in rows:
        if "tts" in row["scores"]:
            reference_rows.append(
                {
                    "model": row["model"],
                    "audio_id": row["audio_id"],
                    "variant": row["variant"],
                    **{
                        metric + "_tts_minus_original": row["scores"]["tts"][metric]
                        - row["scores"]["original"][metric]
                        for metric in ("wer", "cer")
                    },
                }
            )
    csv_file(
        destination / "reference_condition_differences.csv",
        reference_rows,
        ["model", "audio_id", "variant", "wer_tts_minus_original", "cer_tts_minus_original"],
    )
    charts(destination, metrics)
    passed = {
        r["model"]: r["completed"] == r["expected"]
        and r["exit_code"] in (None, 0)
        and not r["startup_failures"]
        and not r["worker_failures_after_startup"]
        for r in coverage
    }
    save_new(
        destination / "status.json",
        {
            "phase": phase,
            "models_passed": passed,
            "common_conversations": len(common),
            "completed_predictions": len(rows),
            "failed_recordings": len(failures),
            "missing_predictions": len(missing),
            "startup_failures": len(startups),
            "worker_failures_after_startup": sum(
                r["worker_failures_after_startup"] for r in coverage
            ),
            "per_model": coverage,
        },
    )
    report = f"""# Experiment 1 — {phase}\n\nPopulation frozen at 80 of 328 synthetic development conversations, 12 families, 160 clips.
This {phase} stage expected {len(expected_entries)} recordings per model. Completed {len(rows)} predictions, {len(failures)} recording failures, {len(missing)} missing predictions and {len(startups)} startup failures.
For every model, expected = completed + failed_recordings + missing_predictions. Startup failures count worker launches and can also cause missing predictions.
Worker stdout/stderr, exit codes and startup tracebacks are persisted under execution/.
All-model paired comparison includes {len(common)} conversations with both audio conditions complete.

Original-script and pronunciation-prepared TTS-input scores are reported independently. TTS input is joined in indexed turn order; neither reference has native-speaker validation.
Pooled WER/CER use summed edit counts and reference lengths. Mean WER/CER weight recordings equally.
Primary WER retains punctuation; punctuation-stripped WER is secondary. CER counts Unicode code points, including spaces/punctuation after comparison normalization.
Medicine precision/recall and exact-recording accuracy use the existing longest-token alias matcher, with mention counts preserved.
Negation accuracy is exact equality of detected cue multisets, alongside cue precision/recall; semantic scope and cross-turn interpretation require separate assessment.
Number and unit scores use the existing vocabulary matcher. Dose/unit literal accuracy measures reproduction of explicit field spans, or literal labelled values that also occur as complete tokens in the original reference. It excludes unsupported textual realizations, does not associate values with the correct medicine, and reports support counts. Empty denominators are blank/null.
RTF is elapsed transcription/scoring-independent wall time divided by audio duration. Model loading is recorded separately; first-call initialization remains in the first recording's latency. Batch size is one; workers execute sequentially.
Pairwise differences are second model minus first, using mean recording error per conversation. Both variants stay grouped. Bootstrap intervals resample conversations (2,000 draws, fixed seed); intervals from smoke samples are descriptive.
No fine tuning or medicine vocabulary bias is applied. The experiment model set contains exactly the three demonstrated adapters. Large-v3 and SraVaani are excluded from this version. The complete benchmark requires explicit integration review.

See metrics_by_model.csv, medicine_metrics.csv, clean_vs_noisy.csv, per_conversation_results.csv, failed_recordings.csv, missing_predictions.csv, startup_failures.csv, coverage_by_model.csv, reference_condition_differences.csv, paired_comparisons.json, and comparison.png. Raw transcript objects and settings are in predictions.jsonl; checkpoint hashes and configurations are retained in each model directory.
"""
    report += "\n## Results\n\n| Model | Audio | Reference | Completed/expected | Pooled WER | Pooled CER | Mean WER | Mean CER | RTF |\n|---|---|---|---|---|---|---|---|---|\n"
    for row in metrics:
        values = [
            row[k] for k in ("pooled_wer", "pooled_cer", "mean_wer", "mean_cer", "corpus_rtf")
        ]
        cells = [f"{v:.4f}" if v is not None else "undefined" for v in values]
        report += (
            f"| {row['model']} | {row['variant']} | {row['reference']} | {row['completed']}/{row['expected']} | "
            + " | ".join(cells)
            + " |\n"
        )
    report += "\n## Coverage\n\n| Model | Expected | Completed | Recording failures | Missing | Startup failures | Exit code |\n|---|---|---|---|---|---|---|\n"
    for row in coverage:
        report += (
            "| "
            + " | ".join(
                str(row[k])
                for k in (
                    "model",
                    "expected",
                    "completed",
                    "failed_recordings",
                    "missing_predictions",
                    "startup_failures",
                    "exit_code",
                )
            )
            + " |\n"
        )
    with (destination / "REPORT.md").open("x", encoding="utf-8") as file:
        file.write(report)


def bootstrap_row(first, second, variant, reference, metric, values):
    lower = upper = mean = None
    if values:
        rng = np.random.default_rng(20261116)
        samples = rng.choice(values, size=(2000, len(values)), replace=True).mean(axis=1)
        lower, upper = [float(v) for v in np.quantile(samples, [0.025, 0.975])]
        mean = float(np.mean(values))
    return dict(
        first=first,
        second=second,
        variant=variant,
        reference=reference,
        metric=metric,
        conversations=len(values),
        mean_difference=mean,
        ci_lower=lower,
        ci_upper=upper,
    )


def charts(destination, metrics):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    for axis, metric in zip(axes, ("pooled_wer", "pooled_cer"), strict=True):
        for offset, variant in enumerate(VARIANTS):
            values = [
                next(
                    r[metric]
                    for r in metrics
                    if r["model"] == m and r["variant"] == variant and r["reference"] == "original"
                )
                for m in MODEL_IDS
            ]
            axis.bar(
                np.arange(3) + offset * 0.35,
                [v if v is not None else np.nan for v in values],
                0.35,
                label=variant,
            )
        axis.set_xticks(
            np.arange(3) + 0.175,
            ["Vaani Whisper\nSmall", "IndicConformer\nINT8 CTC", "Vaani\nINT8 TDT"],
        )
        axis.set_ylabel(metric.replace("_", " "))
        axis.legend()
    fig.suptitle("Original-script reference • synthetic DEV • observed completed recordings")
    fig.savefig(destination / "comparison.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "smoke", "full", "worker", "summarize"])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--phase", choices=["smoke", "full"], default="smoke")
    parser.add_argument("--model", choices=MODEL_IDS)
    parser.add_argument("--review-approved", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.action == "prepare":
        manifest = build_manifest()
        out.mkdir(parents=True, exist_ok=False)
        save_new(out / "input_manifest.json", manifest)
        save_new(
            out / "experiment_config.json",
            {
                "version": 2,
                "models": MODEL_IDS,
                "batch_size": 1,
                "sequential": True,
                "vocabulary_bias": False,
                "excluded_models": ["SraVaani-1.0", "Whisper Large-v3"],
            },
        )
    elif args.action == "worker":
        if not args.model:
            parser.error("--model is required for a worker")
        if args.phase == "full" and not (out / "review_approval.json").exists():
            parser.error("Full workers require integration review approval")
        worker(out, args.phase, args.model)
    elif args.action in ("smoke", "full"):
        phase = args.action
        if (out / phase).exists():
            parser.error("Phase output already exists; create a new experiment directory")
        if phase == "full":
            status = read_json(out / "smoke/summary/status.json")
            configuration = read_json(out / "experiment_config.json")
            if (
                not args.review_approved
                or set(status["models_passed"]) != set(MODEL_IDS)
                or not all(status["models_passed"].values())
                or configuration["models"] != MODEL_IDS
            ):
                parser.error(
                    "Review approval, three passed smoke tests and the exact three-model configuration are required"
                )
            if read_json(out / "input_manifest.json") != build_manifest():
                parser.error("Frozen inputs changed after smoke tests")
            for model in MODEL_IDS:
                if read_json(out / "smoke" / model / "checkpoint.json") != model_metadata(model):
                    parser.error("Model, dependencies or experiment code changed after smoke tests")
            save_new(out / "review_approval.json", {"explicit_cli_review_approval": True})
        for model in MODEL_IDS:
            execute_model(out, phase, model)
        summarize(out, phase)
    else:
        summarize(out, args.phase)


if __name__ == "__main__":
    main()
