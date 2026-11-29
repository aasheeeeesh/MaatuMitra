import pytest

from integration.qualify_whisper_cpp import parse_transcription


def output(text="ಜ್ವರ ಇದೆ."):
    return {
        "params": {"language": "kn", "translate": False},
        "model": {"type": "large-v3"},
        "transcription": [{"text": text}],
    }


def test_cli_json_requires_kannada_large_model():
    assert parse_transcription(output()) == "ಜ್ವರ ಇದೆ."


@pytest.mark.parametrize("text", ["", "Thank you for watching."])
def test_empty_and_wrong_language_output_do_not_qualify(text):
    with pytest.raises(ValueError, match="unexpected-language"):
        parse_transcription(output(text))


def test_translation_does_not_qualify():
    value = output()
    value["params"]["translate"] = True
    with pytest.raises(ValueError, match="Kannada transcription"):
        parse_transcription(value)


def test_partial_qualification_compares_only_common_recordings(tmp_path):
    import csv
    import json

    from integration.experiment1 import counted_score
    from integration.qualify_whisper_cpp import summarize
    from m7_eval.asr_metrics import utterance_metrics

    metrics = utterance_metrics("ಜ್ವರ ಇದೆ.", "ಜ್ವರ ಇದೆ.")
    metrics["terms"] = {kind: counted_score([], []) for kind in ("drug", "negation")}
    scores = {
        "original": metrics,
        "tts": metrics,
        "annotated_fields": {kind: {"hits": 0, "supported": 0} for kind in ("dose", "unit")},
    }
    a = {"audio_id": "clean-a", "conversation": "m1-b3-000", "variant": "clean"}
    b = {"audio_id": "clean-b", "conversation": "m1-e5-008", "variant": "clean"}
    baseline = [
        {**row, "model": "baseline", "status": "completed", "scores": scores} for row in (a, b)
    ]
    predictions = [
        {
            **a,
            "model": "candidate",
            "status": "completed",
            "scores": scores,
            "process": {"wall_s": 2, "exit_code": 0, "peak_rss_bytes": 100},
        },
        {
            **b,
            "model": "candidate",
            "status": "failed",
            "process": {"wall_s": 9, "exit_code": 0, "peak_rss_bytes": 900},
        },
    ]
    summarize(tmp_path, {"entries": [a, b]}, predictions, baseline)
    rows = list(csv.DictReader((tmp_path / "comparison.csv").open(encoding="utf-8")))
    assert all(r["common_completed"] == "1" for r in rows if r["variant"] == "clean")
    status = json.loads((tmp_path / "status.json").read_text(encoding="utf-8"))
    assert status["max_child_peak_rss_bytes"] == 900
    assert status["successful_cli_processes"] == 2
    assert status["failed_recordings"] == 1
    assert not status["cpu_smoke_passed"]
