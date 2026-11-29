"""The recognizer the main app uses after round v6 (results/v6/RESULTS.md).

Transcript text = IndicConformer greedy decoding + Fix A (unbiased). The record is extracted from
this text only. A second decode of the same model output, biased toward the fixed 34-drug list,
is used ONLY to produce unconfirmed drug-name suggestions for the reviewer
(integration/drug_suggestions.py); it never changes the transcript or the record.

It calls exactly the functions that were evaluated in round v6, so the app runs the tested
configuration (integration/tests/test_speech_v6.py checks this against the committed outputs).
No word timestamps or confidences are produced; per-field audio playback shows "no timing".
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

from integration import asr_suggest_v6 as v6
from integration import asr_vocab_bias as v4
from integration import asr_vocab_v5 as v5
from integration.drug_suggestions import suggest
from m2_asr.asr.base import build_transcript, wav_duration_s
from m2_asr.asr.models import MODELS, hardware_string
from m7_eval.asr_metrics import load_terms

ROOT = Path(__file__).resolve().parents[1]
ENGINE = "indicconformer-greedy-fixA+drug-suggestions (round v6)"


class SuggestingRecognizer:
    def __init__(self, cpu_threads: int = 2):
        from ctc_beam_decoder import build_ctcdecoder

        self.name = v4.MODEL
        self.revision = MODELS[v4.MODEL]["revision"]
        self.acoustic = v4.Acoustic(cpu_threads)  # checks the pinned weight SHA-256
        self.hardware = hardware_string("int8 ONNX", cpu_threads)
        self.vocabulary = v5.vocabularies()["v34"]
        self.weight = v5.GRID[v6.SUGGESTION_CONFIG][2]
        self.terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
        self._build = build_ctcdecoder
        self._decoder = None
        self._lock = threading.Lock()

    def settings(self) -> dict:
        return {"engine": ENGINE, **v6.settings()}

    def transcribe_with_suggestions(self, path, audio_id=None, source="tts"):
        path = Path(path)
        with self._lock:
            start = time.perf_counter()
            samples, speech = v4.load_audio(path)
            lp = self.acoustic.log_probs(samples) if speech else None
            if lp is None:
                plain = biased = ""
            else:
                if self._decoder is None:
                    labels = self.acoustic.labels()
                    self._decoder = self._build(labels)
                    if self._decoder.n_columns != len(labels):
                        raise ValueError("Decoder vocabulary does not line up with the model")
                plain = v5.fix_a(v4.greedy(lp, self.acoustic.labels()))
                biased = v5.fix_a(
                    self._decoder.decode(
                        lp, **v4.BEAM, hotwords=self.vocabulary, hotword_weight=self.weight
                    )
                )
            transcript = build_transcript(
                audio_id or path.stem,
                source,
                self.name,
                self.revision,
                plain,
                (time.perf_counter() - start) * 1000,
                wav_duration_s(path),
                self.hardware,
            )
        return transcript, suggest(plain, biased, self.terms)

    def transcribe(self, path, audio_id=None, source="tts"):
        return self.transcribe_with_suggestions(path, audio_id, source)[0]
