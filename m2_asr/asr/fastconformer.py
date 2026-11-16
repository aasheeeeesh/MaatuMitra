"""Kannada FastConformer TDT using maintained ONNX-ASR preprocessing and decoding."""

from __future__ import annotations

import time
from pathlib import Path

from .base import ASRAdapter, build_transcript, wav_duration_s
from .models import MODELS, hardware_string


class FastConformerAdapter(ASRAdapter):
    def __init__(self, model_dir: str | Path, cpu_threads=2, non_speech_guard=True):
        import onnx_asr
        import onnxruntime

        self.name = "vaani-fastconformer-kannada-int8"
        self.revision = MODELS[self.name]["revision"]
        self.cpu_threads = cpu_threads
        self.non_speech_guard = non_speech_guard
        self.hardware = hardware_string("int8 ONNX TDT", cpu_threads)
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = cpu_threads
        options.inter_op_num_threads = 1
        self.recognizer = onnx_asr.load_model(
            "nemo-conformer-tdt",
            Path(model_dir),
            quantization="int8",
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )

    def settings(self):
        return {
            "language": "kn",
            "decoder": "tdt",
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
        if not self.non_speech_guard or get_speech_timestamps(samples):
            text = self.recognizer.recognize(samples, sample_rate=16000)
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
