"""Guards for round v5 (no model is loaded here)."""

from integration import asr_vocab_v5 as v5


def test_fix_a_rejoins_only_before_signs_that_cannot_start_a_word():
    assert v5.fix_a("ಕೆಮ್ಮು ನ ಾಲ್ಕು ದಿನ") == "ಕೆಮ್ಮು ನಾಲ್ಕು ದಿನ"
    assert v5.fix_a("ಒಂದು  ್ ಮಾತ್ರೆ") == "ಒಂದು್ ಮಾತ್ರೆ"
    unchanged = "ಮಗುವಿಗೆ ಕೆಮ್ಮು ಇದೆಯಾ ಎಷ್ಟು ದಿನದಿಂದ Tablet doxy"
    assert v5.fix_a(unchanged) == unchanged  # ordinary word starts are never touched
    assert len(v5.fix_a("ನ ಾಲ್ಕು")) == len("ನ ಾಲ್ಕು") - 1  # only whitespace is removed


def test_fix_b_removes_only_names_shorter_than_four_clusters():
    v = v5.vocabularies()
    removed = set(v["v34"]) - set(v["v33"])
    assert removed == {"ಜಿಂಕ್"}  # zinc, 2 grapheme clusters; next shortest has 5
    assert all(v5.clusters(n) >= 4 for n in v["v33"])
    assert v5.clusters("ಜಿಂಕ್") == 2


def test_grid_matches_the_protocol():
    assert set(v5.GRID) == {
        "greedy_a",
        "beam_a",
        "v34_w20_a",
        "v33_w15_a",
        "v33_w20_a",
        "v33_w25_a",
        "v33_w30_a",
    }
    assert all(v5.settings_for(n)["fix_a_rejoin_before_vowel_sign"] for n in v5.GRID)


def test_plan_uses_only_unused_dev_conversations():
    plan_file = v5.OUT / "plan.json"
    if not plan_file.is_file():
        import pytest

        pytest.skip("v5 plan not written yet")
    plan = v5.read_json(plan_file)
    v4 = set(plan["excluded_v4_conversations"])
    sel, conf, res = (
        set(plan["selection_conversations"]),
        set(plan["confirmation_conversations"]),
        set(plan["reserve_conversations"]),
    )
    dev = set((v5.ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())
    assert len(sel) == 9 and len(conf) == 18
    assert not (sel | conf | res) & v4
    assert not sel & conf and not (sel | conf) & res
    assert sel | conf | res <= dev
