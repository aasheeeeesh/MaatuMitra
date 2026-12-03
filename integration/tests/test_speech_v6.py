"""The app's recognizer must reproduce the committed round-v6 outputs exactly."""

from pathlib import Path

import pytest

from integration import asr_suggest_v6 as v6
from integration.pipeline import fs_path, read_json

ROOT = Path(__file__).resolve().parents[2]
# One clip with a correct suggestion, one with a wrong ("zinc") suggestion, one control.
CLIPS = (
    "m1-e4-015__mms_kan_base__white_snr10",
    "m1-g6-009__mms_kan_base__white_snr10",
    "control-noise",
)


@pytest.fixture(scope="module")
def recognizer():
    try:
        from integration.speech_v6 import SuggestingRecognizer

        return SuggestingRecognizer()
    except (FileNotFoundError, ImportError, ValueError, KeyError) as exc:
        pytest.skip(f"IndicConformer model or decoder not available: {exc}")


@pytest.mark.parametrize("clip", CLIPS)
def test_app_recognizer_reproduces_round_v6(recognizer, clip):
    saved_file = v6.OUT / "v6" / f"{clip}.json"
    if not fs_path(saved_file).is_file():
        pytest.skip("round v6 outputs not present")
    saved = read_json(saved_file)
    audio = ROOT / saved["input"]["audio_file"]
    if not fs_path(audio).is_file():
        pytest.skip("experiment audio not present")
    transcript, suggestions = recognizer.transcribe_with_suggestions(fs_path(audio), clip, "tts")
    assert transcript["text"] == saved["transcript"]["text"]
    assert suggestions == saved["suggestions"]
    assert recognizer.settings()["text"] == saved["settings"]["text"]


def test_suggestions_never_change_the_transcript(recognizer):
    saved = read_json(v6.OUT / "v6" / f"{CLIPS[0]}.json")
    transcript, suggestions = recognizer.transcribe_with_suggestions(
        fs_path(ROOT / saved["input"]["audio_file"]), CLIPS[0], "tts"
    )
    assert suggestions, "this clip is expected to carry suggestions"
    assert transcript["text"] == saved["transcript"]["text"]
    for s in suggestions:
        span = s["plain_span"]
        assert transcript["text"][span["start"] : span["end"]] == span["text"]
        assert s["status"].startswith("unconfirmed")
