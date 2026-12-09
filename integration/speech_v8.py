"""The recognizer the main app uses after round v8 (results/v8/RESULTS.md, passed 7/7).

Text = IndicConformer beam search, with non-critical regions taken from a decode fused with a
general Kannada Wikipedia trigram (never a region holding a negation cue, number or unit), then
script repair and the written form. Drug suggestions keep the v6 rule: a second decode biased
toward the 34-drug list, shown only as unconfirmed suggestions, never written into the text or
record. It calls exactly the functions evaluated in round v8; integration/tests/test_speech_v8.py
checks it against the committed outputs.

The 450 MB language model is loaded on first use (about a minute on this CPU); `warm()` loads it
ahead of time. Run `uv run python -m integration.kn_lm` once to build it.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np

from integration import asr_v7 as v7
from integration import asr_v8 as v8
from integration import asr_vocab_bias as v4
from integration import asr_vocab_v5 as v5
from integration.drug_suggestions import suggest
from m2_asr.asr.base import build_transcript, wav_duration_s
from m2_asr.asr.models import MODELS, hardware_string
from m7_eval.asr_metrics import load_terms

ROOT = Path(__file__).resolve().parents[1]
CONFIG = "protected_lm_a05_b05_RW"  # results/v8/frozen.json
ENGINE = "indicconformer-beam+protected-wikipedia-lm+repair+written-form (round v8)"


class ProtectedLmRecognizer:
    def __init__(self, cpu_threads: int = 2):
        if not v7.ARPA.is_file():
            raise FileNotFoundError(f"Language model missing: {v7.ARPA} (run integration.kn_lm)")
        self.name = v4.MODEL
        self.revision = MODELS[v4.MODEL]["revision"]
        self.acoustic = v4.Acoustic(cpu_threads)  # checks the pinned weight SHA-256
        self.acoustic.log_probs(np.zeros(16000, dtype=np.float32))  # sets the column mask
        self.hardware = hardware_string("int8 ONNX", cpu_threads)
        self.terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
        self.vocabulary = v5.vocabularies()["v34"]
        self.weight = v5.GRID["v34_w20_a"][2]
        self.lm = v8.CONFIGS[CONFIG][1]
        self._plain = self._fused = None
        self._lock = threading.Lock()

    def settings(self) -> dict:
        return {"engine": ENGINE, "text": v8.settings(CONFIG)}

    def _decoders(self):
        from ctc_beam_decoder import build_ctcdecoder

        labels = self.acoustic.labels()
        if self._plain is None:
            self._plain = build_ctcdecoder(labels)
        if self._fused is None:
            a, b = v8.LM_GRID[self.lm]
            self._fused = build_ctcdecoder(labels, kenlm_model_path=str(v7.ARPA), alpha=a, beta=b)
        for d in (self._plain, self._fused):
            if d.n_columns != len(labels) or labels[d.blank_id] != "":
                raise ValueError("Decoder vocabulary does not line up with the model")
        return self._plain, self._fused

    def warm(self) -> None:
        with self._lock:
            self._decoders()

    def transcribe_with_suggestions(self, path, audio_id=None, source="tts"):
        path = Path(path)
        with self._lock:
            start = time.perf_counter()
            samples, speech = v4.load_audio(path)
            lp = self.acoustic.log_probs(samples) if speech else None
            if lp is None:
                text = biased = ""
            else:
                plain_d, fused_d = self._decoders()
                plain = v7.repair(v5.fix_a(plain_d.decode(lp, **v4.BEAM)))
                fused = v7.repair(v5.fix_a(fused_d.decode(lp, **v4.BEAM)))
                text = v7.written_form(v8.protected(plain, fused, self.terms))
                biased = v5.fix_a(
                    plain_d.decode(
                        lp, **v4.BEAM, hotwords=self.vocabulary, hotword_weight=self.weight
                    )
                )
            transcript = build_transcript(
                audio_id or path.stem,
                source,
                self.name,
                self.revision,
                text,
                (time.perf_counter() - start) * 1000,
                wav_duration_s(path),
                self.hardware,
            )
        return transcript, suggest(text, biased, self.terms)

    def review_medicine_candidates(self, transcript, record, suggestions):
        from integration.drug_suggestions import extra_suggestions

        return extra_suggestions(
            transcript["text"], suggestions, [m["drug"] for m in record["medications"]]
        )

    def transcribe(self, path, audio_id=None, source="tts"):
        return self.transcribe_with_suggestions(path, audio_id, source)[0]
