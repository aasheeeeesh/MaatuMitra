"""Guards for drug suggestions and round v6 (no model is loaded here)."""

from pathlib import Path

import pytest

from integration import asr_suggest_v6 as v6
from integration.drug_suggestions import score, suggest
from m7_eval.asr_metrics import load_terms

ROOT = Path(__file__).resolve().parents[2]
TERMS = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
PARA = TERMS.drugs and next(" ".join(s) for d, s in TERMS.drugs if d == "paracetamol")


def test_suggestion_points_at_the_garbled_span_and_leaves_text_alone():
    plain = "ಯಾರ ಸಟ ಮಾಲ್ ಒಂದು ಮಾತ್ರೆ"
    biased = f"{PARA} ಒಂದು ಮಾತ್ರೆ"
    before = plain
    out = suggest(plain, biased, TERMS)
    assert plain == before  # nothing is edited
    assert [s["drug"] for s in out] == ["paracetamol"]
    span = out[0]["plain_span"]
    assert plain[span["start"] : span["end"]] == span["text"] == "ಯಾರ ಸಟ ಮಾಲ್"
    assert out[0]["status"].startswith("unconfirmed")


def test_no_suggestion_when_plain_text_already_has_the_drug_or_texts_match():
    text = f"{PARA} ಒಂದು ಮಾತ್ರೆ"
    assert suggest(text, text, TERMS) == []
    assert suggest("", "", TERMS) == []


def test_score_counts_correct_and_wrong_suggestions_per_clip():
    reference = f"{PARA} ಒಂದು ಮಾತ್ರೆ"
    plain = "ಯಾರ ಸಟ ಒಂದು ಮಾತ್ರೆ"
    good = [{"drug": "paracetamol"}]
    bad = [{"drug": "zinc"}]
    assert score(reference, plain, good, TERMS)["correct"] == 1
    s = score(reference, plain, bad, TERMS)
    assert s["correct"] == 0 and s["wrong"] == 1 and s["wrong_drugs"] == ["zinc"]


def _t(num=60, neg=10, extra=0, false=0, controls=0):
    return {
        "number": {"hits": num},
        "negation": {"hits": neg},
        "drug": {"extra": extra},
        "false_medication_entries": false,
        "control_nonempty": controls,
    }


def test_criteria_need_every_condition():
    sugg = {"missed_mentions": 40, "suggestions": 20, "correct": 18}
    assert all(v6.criteria(_t(), _t(), -0.05, sugg, 0).values())
    assert not v6.criteria(_t(), _t(num=59), -0.05, sugg, 0)["2_numbers_and_negation_not_worse"]
    low = {"missed_mentions": 40, "suggestions": 10, "correct": 10}
    assert not v6.criteria(_t(), _t(), -0.05, low, 0)["5_suggestion_coverage_ge_0.30"]
    sloppy = {"missed_mentions": 40, "suggestions": 30, "correct": 18}
    assert not v6.criteria(_t(), _t(), -0.05, sloppy, 0)["6_suggestion_precision_ge_0.75"]
    assert not v6.criteria(_t(), _t(), -0.05, sugg, 1)["4_controls_empty_and_unsuggested"]


def test_plan_uses_only_reserve_conversations():
    if not (v6.OUT / "plan.json").is_file():
        pytest.skip("v6 plan not written yet")
    plan = v6.read_json(v6.OUT / "plan.json")
    assert len(plan["conversations"]) == 26
    assert not set(plan["conversations"]) & set(plan["excluded_conversations"])
    speech = [e for e in plan["entries"] if e["variant"] != "non_speech"]
    assert len(speech) == 52
