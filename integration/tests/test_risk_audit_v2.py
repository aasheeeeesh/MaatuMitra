from integration.risk_audit_v2 import observations
from m2_asr.asr.base import build_transcript


def test_deleted_reference_number_stays_in_risk_audit_denominator():
    asr = build_transcript("dev-risk", "tts", "test", "v1", "take mg", 1, 1, "test")
    out = observations(asr, "take 500 mg", set())
    assert out["reference_critical_tokens"] == 2
    assert out["unmatched_reference_critical_tokens"] == 1
    assert out["predicted"][0]["conf"] is None


def test_repeated_number_cannot_hide_an_omission_by_set_membership():
    asr = build_transcript("dev-risk", "tts", "test", "v1", "500", 1, 1, "test")
    out = observations(asr, "500 500", set())
    assert out["reference_critical_tokens"] == 2
    assert out["unmatched_reference_critical_tokens"] == 1
