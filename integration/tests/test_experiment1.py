"""Regression checks for pairing, scoring and report coverage in Experiment 1."""

import json

import pytest

from integration import experiment1 as exp


@pytest.fixture(scope="module")
def manifest():
    try:
        return exp.build_manifest()
    except FileNotFoundError as exc:  # audio is git-ignored; a fresh clone does not have it
        pytest.skip(f"experiment recording not present: {exc.filename}")


def indexed_rows(manifest):
    return [
        dict(
            conv_id=e["conversation"],
            split="dev",
            voice=e["voice"],
            variant=e["variant"],
            audio_id=e["audio_id"],
        )
        for e in manifest["entries"]
    ]


def test_inventory_hashes_and_reference_conditions(manifest):
    assert len(manifest["entries"]) == 160
    assert len({e["conversation"] for e in manifest["entries"]}) == 80
    assert len({e["family"] for e in manifest["entries"]}) == 12
    assert all(e["reference_tts"] for e in manifest["entries"])
    assert any(e["reference_tts"] != e["reference_original"] for e in manifest["entries"])


@pytest.mark.parametrize("damage", ["missing", "duplicate", "test", "voice"])
def test_reject_invalid_pairs(manifest, damage):
    rows = indexed_rows(manifest)
    if damage == "missing":
        rows.pop()
    elif damage == "duplicate":
        rows.append(rows[0])
    else:
        rows[0]["split" if damage == "test" else "voice"] = (
            "test" if damage == "test" else "other_voice"
        )
    with pytest.raises(ValueError):
        exp.validate_pairs(rows, {e["conversation"] for e in manifest["entries"]})


def test_counted_mentions_and_zero_denominators():
    result = exp.counted_score(["a", "a", "b"], ["a", "c"])
    assert (result["hits"], result["missing"], result["extra"]) == (1, 2, 1)
    assert exp.ratio(0, 0) is None
    assert exp.contains_span("dose 500 mg", "500")
    assert not exp.contains_span("dose 1500 mg", "500")


def test_bootstrap_preserves_identical_differences():
    row = exp.bootstrap_row("a", "b", "both", "original", "wer", [0.2, 0.2, 0.2])
    assert row["ci_lower"] == pytest.approx(0.2)
    assert row["ci_upper"] == pytest.approx(0.2)


def test_exclusive_output_preserves_previous_result(tmp_path):
    path = tmp_path / "result.json"
    exp.save_new(path, {"original": True})
    with pytest.raises(FileExistsError):
        exp.save_new(path, {"original": False})
    assert exp.read_json(path) == {"original": True}


def test_report_failure_coverage_and_common_pairs(tmp_path, manifest):
    exp.save_new(tmp_path / "input_manifest.json", manifest)
    terms = exp.load_terms(exp.ROOT, exp.ROOT / "m7_eval/configs/critical_terms.yaml")
    entries = [e for e in manifest["entries"] if e["conversation"] in exp.SMOKE_IDS]
    for model in exp.MODEL_IDS:
        directory = tmp_path / "smoke" / model
        directory.mkdir(parents=True)
        with (directory / "predictions.jsonl").open("w", encoding="utf-8") as file:
            for index, entry in enumerate(entries):
                if model == "indicconformer_ctc_int8" and index == 0:
                    continue
                row = {
                    "model": model,
                    "phase": "smoke",
                    "status": "completed",
                    "audio_id": entry["audio_id"],
                    "conversation": entry["conversation"],
                    "family": entry["family"],
                    "variant": entry["variant"],
                    "duration_s": entry["duration_s"],
                    "latency_s": 0.1,
                    "real_time_factor": 0.01,
                    "scores": exp.score(entry, entry["reference_original"], terms),
                }
                file.write(json.dumps(row) + "\n")
    exp.summarize(tmp_path, "smoke")
    status = exp.read_json(tmp_path / "smoke/summary/status.json")
    assert status["failed_recordings"] == 0
    assert status["missing_predictions"] == 1
    assert status["startup_failures"] == 0
    assert status["common_conversations"] == 1
    assert not status["models_passed"]["indicconformer_ctc_int8"]
    assert (tmp_path / "smoke/summary/comparison.png").is_file()
    with pytest.raises(FileExistsError):
        exp.summarize(tmp_path, "smoke")


def test_hash_corruption_is_rejected(monkeypatch):
    original = exp.digest

    def changed_digest(path):
        if str(path).endswith(".wav"):
            return "corrupted"
        return original(path)

    monkeypatch.setattr(exp, "digest", changed_digest)
    with pytest.raises(ValueError, match="audio hash"):
        exp.build_manifest()


def test_references_are_scored_independently(manifest):
    entry = next(
        e
        for e in manifest["entries"]
        if exp.compare_norm(e["reference_original"]) != exp.compare_norm(e["reference_tts"])
    )
    terms = exp.load_terms(exp.ROOT, exp.ROOT / "m7_eval/configs/critical_terms.yaml")
    scores = exp.score(entry, entry["reference_original"], terms)
    assert scores["original"]["wer"] == 0
    assert scores["original"]["cer"] == 0
    assert scores["tts"]["cer"] > 0


def test_literal_dose_support_requires_reference_evidence(manifest, monkeypatch):
    entry = dict(
        manifest["entries"][0],
        reference_original="medicine 500 mg",
        reference_tts="medicine 500 mg",
    )
    terms = exp.load_terms(exp.ROOT, exp.ROOT / "m7_eval/configs/critical_terms.yaml")
    monkeypatch.setattr(
        exp,
        "read_json",
        lambda _: {
            "gold_record": {
                "medications": [
                    {"dose_value": 500, "dose_unit": "mg"},
                    {"dose_value": 250, "dose_unit": "ml"},
                ]
            }
        },
    )
    scores = exp.score(entry, "medicine 1500 mg", terms)["annotated_fields"]
    assert scores["dose"]["supported"] == 1
    assert scores["dose"]["hits"] == 0
    assert scores["unit"]["supported"] == 1
    assert scores["unit"]["hits"] == 1


def test_full_run_requires_explicit_review(tmp_path, monkeypatch):
    import sys

    monkeypatch.setattr(sys, "argv", ["experiment1", "full", "--out", str(tmp_path)])
    monkeypatch.setattr(exp, "read_json", lambda _: {"models_passed": {"a": True}})

    def forbidden_launch(*args, **kwargs):
        pytest.fail("Full benchmark launched without review")

    monkeypatch.setattr(exp.subprocess, "run", forbidden_launch)
    with pytest.raises(SystemExit) as error:
        exp.main()
    assert error.value.code == 2
    assert not (tmp_path / "review_approval.json").exists()


def test_startup_failure_persists_traceback_and_counts_missing(tmp_path, manifest, monkeypatch):
    exp.save_new(tmp_path / "input_manifest.json", manifest)
    model = next(iter(exp.MODEL_IDS))

    def broken_metadata(_):
        raise RuntimeError("checkpoint unavailable")

    monkeypatch.setattr(exp, "model_metadata", broken_metadata)
    with pytest.raises(RuntimeError, match="checkpoint unavailable"):
        exp.worker(tmp_path, "smoke", model)
    detail = exp.read_json(tmp_path / "smoke" / model / "startup_failure.json")
    assert "RuntimeError: checkpoint unavailable" in detail["traceback"]
    logs = tmp_path / "smoke/execution" / model
    exp.save_new(
        logs / "process.json",
        {
            "exit_code": 1,
            "startup_failed": True,
            "worker_failed_after_startup": False,
            "stderr_file": "smoke/execution/stderr.log",
            "stderr": detail["traceback"],
        },
    )
    monkeypatch.setattr(exp, "charts", lambda *args: None)
    exp.summarize(tmp_path, "smoke")
    status = exp.read_json(tmp_path / "smoke/summary/status.json")
    assert status["startup_failures"] == 1
    assert status["failed_recordings"] == 0
    assert status["missing_predictions"] == 12
    coverage = {r["model"]: r for r in status["per_model"]}
    assert coverage[model]["expected"] == 4
    assert coverage[model]["completed"] == 0
    assert coverage[model]["exit_code"] == 1
    assert coverage[model]["startup_failures"] == 1


def test_recording_failure_and_late_worker_exit_are_separate(tmp_path, manifest, monkeypatch):
    exp.save_new(tmp_path / "input_manifest.json", manifest)
    model = next(iter(exp.MODEL_IDS))
    entry = next(e for e in manifest["entries"] if e["conversation"] in exp.SMOKE_IDS)
    destination = tmp_path / "smoke" / model
    destination.mkdir(parents=True)
    row = {
        "model": model,
        "audio_id": entry["audio_id"],
        "status": "failed",
        "error": "decode failed",
        "traceback": "RuntimeError: decode failed",
    }
    (destination / "predictions.jsonl").write_text(json.dumps(row) + "\n")
    exp.save_new(
        tmp_path / "smoke/execution" / model / "process.json",
        {
            "exit_code": 9,
            "startup_failed": False,
            "worker_failed_after_startup": True,
            "stderr_file": "stderr.log",
            "stderr": "worker stopped after startup",
        },
    )
    monkeypatch.setattr(exp, "charts", lambda *args: None)
    exp.summarize(tmp_path, "smoke")
    status = exp.read_json(tmp_path / "smoke/summary/status.json")
    assert status["startup_failures"] == 0
    assert status["worker_failures_after_startup"] == 1
    assert status["failed_recordings"] == 1
    assert status["missing_predictions"] == 11
    assert all(
        r["expected"] == r["completed"] + r["failed_recordings"] + r["missing_predictions"]
        for r in status["per_model"]
    )


def test_parent_captures_startup_stderr_and_exit_code(tmp_path, monkeypatch):
    import subprocess

    def fake_run(command, **kwargs):
        kwargs["stdout"].write("loading checkpoint\n")
        kwargs["stderr"].write("Traceback\nRuntimeError: startup failed\n")
        return subprocess.CompletedProcess(command, 3)

    monkeypatch.setattr(exp.subprocess, "run", fake_run)
    model = next(iter(exp.MODEL_IDS))
    evidence = exp.execute_model(tmp_path, "smoke", model)
    assert evidence["startup_failed"]
    assert evidence["exit_code"] == 3
    assert "Traceback" in evidence["stderr"]
    assert (tmp_path / evidence["stdout_file"]).read_text(
        encoding="utf-8"
    ) == "loading checkpoint\n"
    with pytest.raises(FileExistsError):
        exp.execute_model(tmp_path, "smoke", model)
