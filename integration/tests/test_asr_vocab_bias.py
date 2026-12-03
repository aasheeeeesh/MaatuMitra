"""Guards for the pre-registered drug-vocabulary experiment (no model is loaded here)."""

import numpy as np

from integration import asr_vocab_bias as vb


def test_vocabularies_come_from_the_lexicon_and_are_fixed():
    v = vb.vocabularies()
    assert len(v["v6"]) == 6
    assert len(v["v34"]) >= 30 and len(set(v["v34"])) == len(v["v34"])
    assert set(v["v6"]) <= set(v["v34"])
    assert v == vb.vocabularies()  # deterministic, no per-recording input


def test_config_grid_matches_the_protocol():
    c = vb.configs()
    assert set(c) == {"greedy", "beam"} | {
        f"{v}_w{w}" for v in ("v6", "v34") for w in (3, 6, 10, 15, 20)
    }


def test_greedy_collapses_repeats_drops_blank_and_splits_words():
    labels = ["", "▁ಪ್ಯಾ", "ರ", "▁ಬೇಡ"]
    frames = [1, 1, 0, 2, 2, 0, 0, 3]  # argmax indices per frame
    lp = np.full((len(frames), len(labels)), -9.0, dtype=np.float32)
    lp[np.arange(len(frames)), frames] = 0.0
    assert vb.greedy(lp, labels) == "ಪ್ಯಾರ ಬೇಡ"


def _report(drug_hits, extras=0, controls=0, cer=0.2, num=5, neg=5, missing=10, false=0):
    return {
        "cer": cer,
        "drug": {"hits": drug_hits, "reference_mentions": 20, "extra": extras},
        "number": {"hits": num, "reference_mentions": 26, "extra": 0},
        "unit": {"hits": 0, "reference_mentions": 22, "extra": 0},
        "negation": {"hits": neg, "reference_mentions": 12, "extra": 0},
        "control_nonempty": controls,
        "medication_entries_missing": missing,
        "false_medication_entries": false,
    }


def _grid(**overrides):
    report = {n: _report(2) for n in vb.configs()}
    report.update(overrides)
    return report


def test_rule_rejects_drug_insertions_and_noisy_controls_even_with_more_hits():
    d = vb.decide(
        _grid(
            greedy=_report(2),
            beam=_report(2),
            v34_w20=_report(15, extras=3, missing=2),
            v6_w15=_report(15, controls=1, missing=2),
        )
    )
    assert "v34_w20" not in d["eligible"] and "v6_w15" not in d["eligible"]
    assert d["passes_gain_gate"] is False


def test_rule_carries_forward_only_a_real_gain():
    d = vb.decide(_grid(greedy=_report(2), beam=_report(2), v34_w10=_report(7, missing=6)))
    assert d["chosen"] == "v34_w10" and d["passes_gain_gate"] is True
    small = vb.decide(_grid(greedy=_report(2), beam=_report(2), v34_w10=_report(5, missing=6)))
    assert small["passes_gain_gate"] is False  # +3 drug hits is below the +4 gate


def test_rule_rejects_worse_cer_numbers_or_negation():
    d = vb.decide(
        _grid(
            greedy=_report(2),
            beam=_report(2),
            v34_w3=_report(9, cer=0.25, missing=1),
            v34_w6=_report(9, num=4, missing=1),
            v34_w10=_report(9, neg=4, missing=1),
        )
    )
    assert not {"v34_w3", "v34_w6", "v34_w10"} & set(d["eligible"])


def test_confirmation_criteria_require_every_condition():
    base = _report(2, missing=40, false=0)
    good = _report(12, extras=1, missing=30, false=1)
    assert all(vb.confirmation_criteria(base, good, cer_ci_hi=-0.01).values())
    assert not vb.confirmation_criteria(base, good, cer_ci_hi=0.01)["4_paired_cer_ci_below_zero"]
    too_many = _report(12, extras=3, missing=30, false=1)
    assert not vb.confirmation_criteria(base, too_many, -0.01)["2_no_new_invention_problem"]
    weak = _report(12, missing=33)
    assert not vb.confirmation_criteria(base, weak, -0.01)["1_medication_rows_missing_le_0.8x"]
    noisy = _report(12, missing=30, controls=1)
    assert not vb.confirmation_criteria(base, noisy, -0.01)["6_controls_empty"]


def test_frozen_config_matches_current_settings():
    if not (vb.OUT / "frozen.json").is_file():
        import pytest

        pytest.skip("no frozen configuration in this checkout")
    assert vb.frozen_config() in vb.configs()
