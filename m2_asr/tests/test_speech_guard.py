import sys
import types
from types import SimpleNamespace

import pytest

from m2_asr.asr.whisper_ct2 import FasterWhisperAdapter


@pytest.mark.parametrize("speech", [False, True])
def test_reject_only_guard_never_trims_accepted_audio(tmp_path, monkeypatch, speech):
    import wave

    path = tmp_path / "synthetic.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\0\0" * 16000)
    monkeypatch.setitem(
        sys.modules,
        "faster_whisper.audio",
        SimpleNamespace(decode_audio=lambda *a, **k: "full samples"),
    )
    monkeypatch.setitem(
        sys.modules,
        "faster_whisper.vad",
        SimpleNamespace(
            get_speech_timestamps=lambda *a: [{"start": 100, "end": 200}] if speech else []
        ),
    )
    adapter = object.__new__(FasterWhisperAdapter)
    adapter.non_speech_guard = True
    adapter.name, adapter.revision, adapter.hardware = "fixture", "v1", "test"
    adapter.language, adapter.beam_size, adapter.word_timestamps = "kn", 3, False
    adapter.vad_filter, adapter.initial_prompt = False, None
    adapter.hotwords = None
    calls = []

    def transcribe(file, **kwargs):
        calls.append((file, kwargs))
        return [types.SimpleNamespace(text="500 mg")], None

    adapter.model = SimpleNamespace(transcribe=transcribe)
    out = adapter.transcribe(path)
    assert bool(out["text"]) is speech
    if speech:
        assert calls[0][0] == str(path)  # The complete original file, no VAD trimming.
        assert calls[0][1]["vad_filter"] is False
    else:
        assert calls == []
