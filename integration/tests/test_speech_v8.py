"""The app's recognizer must reproduce the committed round-v8 confirmation outputs exactly."""

from pathlib import Path

import pytest

from integration import asr_v8 as v8
from integration.pipeline import fs_path, read_json
from integration.speech_v8 import CONFIG

ROOT = Path(__file__).resolve().parents[2]
FOLDER = v8.OUT / "confirmation" / CONFIG


def _clips():
    if not fs_path(FOLDER).is_dir():
        return []
    rows = [read_json(f) for f in sorted(fs_path(FOLDER).glob("*.json"))]
    with_sugg = [r for r in rows if r["suggestions"]][:1]
    with_digits = [r for r in rows if any(ch.isdigit() for ch in r["transcript"]["text"])][:1]
    control = [r for r in rows if r["input"]["variant"] == "non_speech"][:1]
    return [r["input"]["id"] for r in with_sugg + with_digits + control]


@pytest.fixture(scope="module")
def recognizer():
    try:
        from integration.speech_v8 import ProtectedLmRecognizer

        return ProtectedLmRecognizer()
    except (FileNotFoundError, ImportError, ValueError, KeyError) as exc:
        pytest.skip(f"IndicConformer model, decoder or language model not available: {exc}")


def test_frozen_config_is_the_app_config():
    frozen = v8.OUT / "frozen.json"
    if not fs_path(frozen).is_file():
        pytest.skip("round v8 outputs not present")
    assert read_json(frozen)["config"] == CONFIG


@pytest.mark.parametrize("clip", _clips())
def test_app_recognizer_reproduces_round_v8(recognizer, clip):
    saved = read_json(FOLDER / f"{clip}.json")
    audio = ROOT / saved["input"]["audio_file"]
    if not fs_path(audio).is_file():
        pytest.skip("experiment audio not present (WAVs are not in git)")
    transcript, suggestions = recognizer.transcribe_with_suggestions(fs_path(audio), clip, "tts")
    assert transcript["text"] == saved["transcript"]["text"]
    assert suggestions == saved["suggestions"]
    assert recognizer.settings()["text"] == saved["settings"]


def test_protection_keeps_critical_words():
    from m7_eval.asr_metrics import load_terms

    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    plain = "ಜ್ವರ ಇಲ್ಲ ಮಾತ್ರರೆ ತೆಗೆದು"
    fused = "ಜ್ವರ ಇದೆ ಮಾತ್ರೆ ತೆಗೆದು"
    out = v8.protected(plain, fused, terms)
    assert "ಇಲ್ಲ" in out.split()  # a negation the LM tried to change is kept
