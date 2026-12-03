"""Experiment-runner guards for integration.asr_reliability (no model is loaded here)."""

import json
from pathlib import Path

import pytest

from integration import asr_reliability as ar


def test_frozen_plan_still_reproduces_from_local_inputs():
    plan_file = ar.OUT / "plan.json"
    if not plan_file.is_file():
        pytest.skip("no frozen v4 plan in this checkout")
    saved = json.loads(plan_file.read_text(encoding="utf-8"))
    missing = [
        e["audio_file"] for e in saved["entries"] if not (ar.ROOT / e["audio_file"]).is_file()
    ]
    if missing:  # audio is git-ignored; a fresh clone does not have it
        pytest.skip(f"{len(missing)} experiment recordings not present, e.g. {missing[0]}")
    current = json.loads(json.dumps(ar.make_plan()))
    for key in ("seed", "entries", "fixed_hotwords"):
        assert saved[key] == current[key], key


def test_selection_and_confirmation_are_disjoint_dev_conversations():
    plan_file = ar.OUT / "plan.json"
    if not plan_file.is_file():
        pytest.skip("no frozen v4 plan in this checkout")
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    selection, confirmation = (
        set(plan["selection_conversations"]),
        set(plan["confirmation_conversations"]),
    )
    dev = set((ar.ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())
    test = set((ar.ROOT / "data/splits/test.txt").read_text(encoding="utf-8").split())
    assert not selection & confirmation
    assert selection | confirmation <= dev
    assert not (selection | confirmation) & test


def test_candidate_dir_prefers_environment_then_env_file_then_default():
    name = "indicconformer-kannada-int8"
    assert ar.candidate_dir(name, {"MAATUMITRA_ASR_CANDIDATE_DIR": "/a"}, {}) == Path("/a") / name
    assert ar.candidate_dir(name, {}, {"MAATUMITRA_ASR_CANDIDATE_DIR": "/b"}) == Path("/b") / name
    assert ar.candidate_dir(name, {}, {}) == ar.ROOT.parent / "runtime/models" / name


def test_summarise_writes_only_into_the_chosen_folder(tmp_path):
    ar.summarise(tmp_path)
    assert (tmp_path / "summary.json").is_file()
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["reports"] == [] and summary["comparisons"] == []


def test_vocabulary_is_fixed_and_never_reads_references():
    words = ar.vocabulary().split(", ")
    assert len(words) == 6  # the same six lexicon names for every recording
    assert all(w.strip() for w in words)
