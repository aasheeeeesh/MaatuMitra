import pytest
from streamlit.testing.v1 import AppTest

from integration.trace_examples import ROOT, trace


def test_successful_symptom_example_keeps_both_reference_symptoms():
    result = trace("m1-a2-004", "beam3", "clean")
    symptoms = [row for row in result["field_comparison"] if row["field"].startswith("symptom:")]
    assert len(symptoms) == 2
    assert all(row["comparison"] == "match" for row in symptoms)


def test_low_cer_example_still_loses_the_medication_entry():
    result = trace("m1-b3-000", "beam3", "clean")
    assert result["metrics"]["char_edits"] == 9
    assert result["metrics"]["ref_chars"] == 64
    assert any(
        row["field"] == "paracetamol.status" and row["comparison"] == "missing"
        for row in result["field_comparison"]
    )
    assert result["record"]["medications"] == []


def test_scope_error_is_visible_even_when_transcript_grounding_passes():
    result = trace("m1-d2-004", "beam3", "clean")
    row = next(r for r in result["field_comparison"] if r["field"] == "symptom: cold")
    assert row["reference"] is True and row["output"] is False
    assert row["comparison"] == "different"
    assert result["contracts"]["record"] == []


def test_unlisted_cases_cannot_enter_the_dev_example_explorer():
    with pytest.raises(ValueError):
        trace("not-an-allowed-dev-example", "beam3", "clean")


def test_explorer_can_switch_from_success_to_failure_and_compare_decoders():
    app = AppTest.from_file(str(ROOT / "integration/trace_lab.py"), default_timeout=45).run()
    assert not app.exception
    app.selectbox(key="trace_case").select("m1-b3-000").run()
    assert not app.exception
    comparisons = [df.value for df in app.dataframe if "comparison" in df.value.columns]
    assert any("missing" in frame["comparison"].tolist() for frame in comparisons)
    app.selectbox(key="trace_decoder").select("greedy").run()
    app.selectbox(key="trace_variant").select("white_snr10").run()
    assert not app.exception
