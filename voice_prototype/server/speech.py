"""Local Kannada speech recognition for the MaatuMitra Voice prototype.

Model: IndicConformer 600M, Kannada CTC head, int8 ONNX export
(Docglasses-AI/indic-conformer-600m-sherpa-onnx-int8, pinned revision, MIT licence). It is
downloaded once on first start (about 660 MB) and checked against a pinned SHA-256; no key or
account is needed and audio never leaves the machine.

Decoding uses the configuration that the project's round-v7 experiments tested
("beam + repair + written form"): CTC beam search (beam 128), rejoining split vowel signs,
script repair, then the written form (doses as digits, a few English loanwords in Latin).
Every word keeps a confidence (mean of the best per-frame probability over its frames), so the
app can mark uncertain words instead of guessing.
"""

from __future__ import annotations

import hashlib
import io
import os
import threading
import urllib.request
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import regex
from medicine_context import aligned_proposals, span_proposals, vocabulary

REPO = "Docglasses-AI/indic-conformer-600m-sherpa-onnx-int8"
REVISION = "9fa6d9a76a863c4449935086f56155d3bc3994c1"
FILES = {  # file -> ("sha256" | "gitsha1", expected)
    "indicconformer-kn.int8.onnx": (
        "sha256",
        "cd402a375b7af0f64e3e3cb38d451535dfc1f9c053c67bc39232210e01f9e649",
    ),
    "indicconformer-tokens.txt": ("gitsha1", "ea149122b325eb41060fa573e858a8be29768fa1"),
}
SAMPLE_RATE = 16000
BEAM = {"beam_width": 128, "token_min_logp": -12.0, "beam_prune_logp": -15.0}
BLANK = "<blk>"
LOW_CONFIDENCE = 0.6
NOISY_SNR_DB = 25.0  # below this the recording is called noisy (white noise at 10 dB ~ 15)
SPEECH_MIN_SNR_DB = 4.0  # below this (or too quiet) nothing is treated as speech
SPEECH_MIN_DBFS = -50.0

# ------------------------------------------------------------------ text clean-up (v7 rules)
SIGNS = "ಾ-ೄೆ-ೈೊ-ೌ"
COMBINING_START = regex.compile(r"^[ಁ-ಃ಼ಾ-್ೕೖೢೣ]")
_REPAIRS = (
    (regex.compile("್{2,}"), "್"),  # doubled virama
    (regex.compile(rf"([{SIGNS}])\1+"), r"\1"),  # doubled vowel sign
    (regex.compile(rf"([{SIGNS}])[{SIGNS}]+"), r"\1"),  # vowel sign after vowel sign
    (regex.compile(rf"([ಅ-ಔ])[{SIGNS}್]+"), r"\1"),  # sign after a vowel letter
    (regex.compile(rf"^[{SIGNS}್]+"), ""),  # sign at the start of a word
)


@dataclass
class Word:
    text: str
    confidence: float
    start: float | None = None  # seconds (model frames until transcribe() converts them)
    end: float | None = None


def _join(a: Word, b: Word, text: str) -> Word:
    starts = [x for x in (a.start, b.start) if x is not None]
    ends = [x for x in (a.end, b.end) if x is not None]
    return Word(
        text, min(a.confidence, b.confidence), min(starts, default=None), max(ends, default=None)
    )


@dataclass
class Result:
    text: str
    words: list[Word] = field(default_factory=list)
    speech: bool = True
    noisy: bool = False
    snr_db: float = 0.0
    level_dbfs: float = -120.0
    engine: str = ""
    medicine_candidates: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "text": self.text,
            "words": [
                {
                    "text": w.text,
                    "confidence": round(w.confidence, 3),
                    "low": w.confidence < LOW_CONFIDENCE,
                    "start": None if w.start is None else round(w.start, 2),
                    "end": None if w.end is None else round(w.end, 2),
                }
                for w in self.words
            ],
            "speech": self.speech,
            "noisy": self.noisy,
            "snr_db": round(self.snr_db, 1),
            "level_dbfs": round(self.level_dbfs, 1),
            "engine": self.engine,
            "medicine_candidates": self.medicine_candidates,
        }


def repair_word(word: str) -> str:
    for pattern, replacement in _REPAIRS:
        word = pattern.sub(replacement, word)
    return word


def clean_words(raw: list[Word]) -> list[Word]:
    """Fix A (a word starting with a combining sign joins the previous word) + script repair."""
    joined: list[Word] = []
    for w in raw:
        if joined and COMBINING_START.match(w.text):
            prev = joined[-1]
            joined[-1] = _join(prev, w, prev.text + w.text)
        else:
            joined.append(Word(w.text, w.confidence, w.start, w.end))
    out = []
    for w in joined:
        text = repair_word(w.text)
        if text:
            out.append(Word(text, w.confidence, w.start, w.end))
    return out


# ------------------------------------------------------------------ audio checks
def read_wav(data: bytes) -> np.ndarray:
    """16-bit PCM WAV (any rate, mono or stereo) -> float32 mono at 16 kHz."""
    with wave.open(io.BytesIO(data)) as wav:
        rate, channels, width = wav.getframerate(), wav.getnchannels(), wav.getsampwidth()
        frames = wav.readframes(wav.getnframes())
    if width != 2:
        raise ValueError("Send 16-bit PCM WAV audio")
    x = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)
    if rate != SAMPLE_RATE and len(x):
        n = round(len(x) * SAMPLE_RATE / rate)
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return x


def loudness(x: np.ndarray) -> tuple[float, float]:
    """(speech level in dBFS, signal-to-noise estimate in dB) from 25 ms frame energies."""
    n = SAMPLE_RATE // 40
    if len(x) < n * 4:
        return -120.0, 0.0
    frames = x[: len(x) // n * n].reshape(-1, n)
    energy = (frames**2).mean(axis=1) + 1e-12
    loud, floor = np.percentile(energy, 90), np.percentile(energy, 10)
    return float(10 * np.log10(loud)), float(10 * np.log10(loud / floor))


# ------------------------------------------------------------------ the recognizer
class KannadaRecognizer:
    """Downloads (once), verifies and runs the model. `status` is loading | ready | error."""

    def __init__(
        self, model_dir: str | os.PathLike, threads: int = 2, medicine_mode: str = "combined"
    ):
        if medicine_mode not in {"combined", "span"}:
            raise ValueError("medicine_mode must be combined or span")
        self.medicine_mode = medicine_mode
        self.model_dir = Path(model_dir)
        self.threads = threads
        self.status, self.detail = "loading", "starting"
        self._lock = threading.Lock()
        self.session = self.features = self.labels = self.kept = self.decoder = None

    # --- setup -------------------------------------------------------------
    def start_background(self) -> None:
        threading.Thread(target=self._prepare, daemon=True).start()

    def _prepare(self) -> None:
        try:
            self._download()
            self._load()
            self.status, self.detail = "ready", "IndicConformer Kannada (local, offline)"
        except Exception as exc:  # surfaced by the local status endpoint
            self.status, self.detail = "error", f"{type(exc).__name__}: {exc}"

    @staticmethod
    def _digest(path: Path, kind: str) -> str:
        if kind == "gitsha1":
            data = path.read_bytes()
            return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    def _download(self) -> None:
        self.model_dir.mkdir(parents=True, exist_ok=True)
        for name, (kind, expected) in FILES.items():
            path = self.model_dir / name
            if path.is_file() and self._digest(path, kind) == expected:
                continue
            url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
            self.detail = f"downloading {name}"
            tmp = path.with_suffix(path.suffix + ".part")
            with urllib.request.urlopen(url, timeout=60) as r, tmp.open("wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                done = 0
                while chunk := r.read(1 << 20):
                    f.write(chunk)
                    done += len(chunk)
                    if total:
                        self.detail = f"downloading {name}: {100 * done // total}%"
            if self._digest(tmp, kind) != expected:
                tmp.unlink()
                raise ValueError(f"{name} does not match its pinned checksum")
            tmp.replace(path)

    def _load(self) -> None:
        import onnxruntime
        from onnx_asr.preprocessors.numpy_preprocessor import NemoPreprocessorNumpy

        self.detail = "loading the model"
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = self.threads
        options.inter_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(self.model_dir / "indicconformer-kn.int8.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self.features = NemoPreprocessorNumpy("nemo80")
        lines = (self.model_dir / "indicconformer-tokens.txt").read_text("utf-8").splitlines()
        tokens = [line.rsplit(" ", 1)[0] for line in lines]
        self._log_probs(np.zeros(SAMPLE_RATE, dtype=np.float32))  # fixes the Kannada columns
        self.labels = ["" if tokens[i] == BLANK else tokens[i] for i in self.kept]
        try:
            from ctc_beam_decoder import build_ctcdecoder

            self.decoder = build_ctcdecoder(self.labels)
        except ImportError:  # no wheel for this CPU: greedy decoding (the tested v6 text)
            self.decoder = None

    # --- inference ---------------------------------------------------------
    def _log_probs(self, samples: np.ndarray) -> np.ndarray:
        wave_ = samples.astype(np.float32)[None, :]
        feats, lens = self.features(wave_, np.array([wave_.shape[1]], dtype=np.int64))
        (out,) = self.session.run(
            ["logprobs"], {"audio_signal": feats.astype(np.float32), "length": lens}
        )
        lp = out[0]
        if self.kept is None:
            self.kept = np.flatnonzero(np.isfinite(lp).all(axis=0))
        return lp[:, self.kept]

    def _greedy_words(self, lp: np.ndarray) -> list[Word]:
        best = lp.argmax(axis=1)
        prob = np.exp(lp.max(axis=1))
        words, cur, conf, prev, first, last = [], "", [], None, 0, 0
        for t, index in enumerate(best):
            if index != prev and self.labels[index] != "":
                piece = self.labels[index]
                if piece.startswith("▁") and cur:
                    words.append(Word(cur, float(np.mean(conf)), first, last + 1))
                    cur, conf = "", []
                if not cur:
                    first = t
                cur += piece.replace("▁", "")
                conf.append(prob[t])
                last = t
            prev = index
        if cur:
            words.append(Word(cur, float(np.mean(conf)), first, last + 1))
        return [w for w in words if w.text]

    def _beam_words(self, lp: np.ndarray, **options) -> list[Word]:
        text, _, frames, _, _ = self.decoder.decode_beams(lp, **{**BEAM, **options})[0]
        prob = np.exp(lp.max(axis=1))
        words = []
        for word, (start, end) in frames:
            span = prob[start : max(end, start + 1)]
            words.append(
                Word(word, float(span.mean()) if len(span) else 0.0, start, max(end, start + 1))
            )
        if " ".join(w.text for w in words) != " ".join(text.split()):
            words = [Word(w, 1.0) for w in text.split()]  # keep the decoder's text exactly
        return words

    def transcribe(self, wav_bytes: bytes, medicine_context: bool = False) -> Result:
        if self.status != "ready":
            raise RuntimeError(f"Speech model not ready ({self.detail})")
        samples = read_wav(wav_bytes)
        level, snr = loudness(samples)
        engine = "indicconformer-kn beam" if self.decoder else "indicconformer-kn greedy"
        if level < SPEECH_MIN_DBFS or snr < SPEECH_MIN_SNR_DB:
            return Result("", [], False, False, snr, level, engine)
        candidates = []
        with self._lock:
            lp = self._log_probs(samples)
            raw = self._beam_words(lp) if self.decoder else self._greedy_words(lp)
            seconds_per_frame = len(samples) / SAMPLE_RATE / max(len(lp), 1)
            if medicine_context and self.decoder and self.medicine_mode == "combined":
                biased = self._beam_words(
                    lp, hotwords=list(vocabulary()), hotword_weight=20.0, beam_width=64
                )
                candidates = aligned_proposals(raw, biased, seconds_per_frame)
        for w in raw:  # model frames -> seconds, so the app can play the words back
            if w.start is not None:
                w.start, w.end = w.start * seconds_per_frame, w.end * seconds_per_frame
        words = clean_words(raw)
        text = " ".join(w.text for w in words)
        if medicine_context:
            candidates.extend(
                span_proposals([{"text": w.text, "start": w.start, "end": w.end} for w in words])
            )
        return Result(text, words, bool(words), snr < NOISY_SNR_DB, snr, level, engine, candidates)
