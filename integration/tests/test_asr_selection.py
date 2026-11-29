"""Regressions for selecting a local model through the existing upload entry point."""

from unittest.mock import Mock

import pytest

from integration import live_app
from m2_asr.asr import factory


@pytest.mark.parametrize("model", factory.SUPPORTED_MODELS)
def test_live_factory_honours_explicit_model(monkeypatch, model):
    monkeypatch.setenv("MAATUMITRA_ASR_ENGINE", "model")
    monkeypatch.setenv("MAATUMITRA_ASR_MODEL", model)
    monkeypatch.setenv("MAATUMITRA_ASR_MODEL_DIR", "/local/selected-model")
    chosen = Mock(return_value=object())
    monkeypatch.setattr(factory, "create_adapter", chosen)
    live_app.speech_adapter.cache_clear()
    try:
        assert live_app.speech_adapter() is chosen.return_value
        assert live_app.speech_adapter() is chosen.return_value
        chosen.assert_called_once_with(model, "/local/selected-model")
    finally:
        live_app.speech_adapter.cache_clear()


def test_default_is_the_round_v8_recognizer(monkeypatch):
    for name in ("MAATUMITRA_ASR_ENGINE", "MAATUMITRA_ASR_MODEL", "MAATUMITRA_ASR_MODEL_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(live_app, "read_env_file", lambda: {"MAATUMITRA_ASR_MODEL_DIR": "/old/ct2"})
    from integration import speech_v8

    built = Mock(return_value=object())
    monkeypatch.setattr(speech_v8, "ProtectedLmRecognizer", built)
    chosen = Mock()
    monkeypatch.setattr(factory, "create_adapter", chosen)
    live_app.speech_adapter.cache_clear()
    try:
        assert live_app.speech_adapter() is built.return_value
        chosen.assert_not_called()
    finally:
        live_app.speech_adapter.cache_clear()


def test_whisper_engine_keeps_the_existing_ct2_directory(monkeypatch):
    monkeypatch.delenv("MAATUMITRA_ASR_MODEL", raising=False)
    monkeypatch.delenv("MAATUMITRA_ASR_MODEL_DIR", raising=False)
    monkeypatch.setenv("MAATUMITRA_ASR_ENGINE", "whisper")
    monkeypatch.setattr(live_app, "read_env_file", lambda: {"MAATUMITRA_ASR_MODEL_DIR": "/old/ct2"})
    chosen = Mock()
    monkeypatch.setattr(factory, "create_adapter", chosen)
    live_app.speech_adapter.cache_clear()
    try:
        live_app.speech_adapter()
        chosen.assert_called_once_with("whisper-small-vaani-kannada", "/old/ct2")
    finally:
        live_app.speech_adapter.cache_clear()


def test_wrong_checkpoint_rejected_before_inference(tmp_path):
    (tmp_path / "indicconformer-kn.int8.onnx").write_bytes(b"wrong model")
    with pytest.raises(ValueError, match="Checkpoint hash mismatch"):
        factory.create_adapter("indicconformer-kannada-int8", tmp_path)


def test_unknown_model_rejected(tmp_path):
    with pytest.raises(ValueError, match="Unsupported local recognizer"):
        factory.create_adapter("unqualified-model", tmp_path)
