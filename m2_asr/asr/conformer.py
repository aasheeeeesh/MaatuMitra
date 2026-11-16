"""Pinned Kannada-masked IndicConformer CTC, using the maintained sherpa-onnx runtime."""

from __future__ import annotations

import time
from pathlib import Path

from .base import ASRAdapter, build_transcript, wav_duration_s
from .models import MODELS, hardware_string


class IndicConformerAdapter(ASRAdapter):
    def __init__(self, model_dir: str | Path, cpu_threads: int = 2, non_speech_guard=True):
        import sherpa_onnx

        self.name = "indicconformer-kannada-int8"
        self.revision = MODELS[self.name]["revision"]
        self.hardware = hardware_string("int8 ONNX", cpu_threads)
        self.cpu_threads = cpu_threads
        self.non_speech_guard = non_speech_guard
        directory = Path(model_dir)
        self.recognizer = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
            model=str(directory / "indicconformer-kn.int8.onnx"),
            tokens=str(directory / "indicconformer-tokens.txt"),
            num_threads=cpu_threads,
            sample_rate=16000,
            feature_dim=80,
            decoding_method="greedy_search",
            provider="cpu",
        )

    def settings(self) -> dict:
        return {
            "language": "kn",
            "decoder": "ctc_greedy",
            "compute_type": "int8",
            "cpu_threads": self.cpu_threads,
            "non_speech_guard": self.non_speech_guard,
            "vad_trimming": False,
            "word_timestamps": False,
            "word_confidence": False,
        }

    def transcribe(self, audio_path, audio_id=None, source="tts"):
        from faster_whisper.audio import decode_audio
        from faster_whisper.vad import get_speech_timestamps

        path = Path(audio_path)
        start = time.perf_counter()
        samples = decode_audio(str(path), sampling_rate=16000)
        text = ""
        # Keep every sample in an accepted recording, including context and quiet speech.
        if not self.non_speech_guard or get_speech_timestamps(samples):
            stream = self.recognizer.create_stream()
            stream.accept_waveform(16000, samples)
            self.recognizer.decode_stream(stream)
            text = stream.result.text
        # CTC token scores/times are not calibrated clinical confidence or word
        # boundaries. Leave them null rather than borrowing another model's values.
        return build_transcript(
            audio_id or path.stem,
            source,
            self.name,
            self.revision,
            text,
            (time.perf_counter() - start) * 1000,
            wav_duration_s(path),
            self.hardware,
        )
