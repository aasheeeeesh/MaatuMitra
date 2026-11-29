"""Round v7 (results/v7/PROTOCOL.md): better transcript text from the same acoustic model.

Three changes on top of the deployed v6 text (IndicConformer greedy + Fix A), each switchable:
  R  orthographic repair: generic Kannada script rules (no word lists).
  LM beam search fused with a general Kannada Wikipedia trigram (integration/kn_lm.py).
  W  written form: doses as digits before a dose unit, and the few English loanwords that the
     clinic notes write in Latin script (mg, ml, tablet, injection, fever, ok). Learned from the
     SELECTION conversations' gold convention only; reported separately from R and LM.
Drug names are never rewritten; drug suggestions keep the v6 rule (never written into text).

    uv run python -m integration.asr_v7 --select        # all configs on the selection clips
    uv run python -m integration.asr_v7 --baseline      # Whisper + v6 on the confirmation clips
    uv run python -m integration.asr_v7 --confirm-run   # frozen config on the confirmation clips
    uv run python -m integration.asr_v7 --confirm       # apply the pre-registered criteria
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import numpy as np
import regex

from integration import asr_v7_data as data
from integration import asr_vocab_bias as v4
from integration import asr_vocab_v5 as v5
from integration.asr_reliability import adapter as reliability_adapter
from integration.asr_reliability import checksum, evaluate
from integration.drug_suggestions import score, suggest
from integration.kn_lm import ARPA
from integration.pipeline import fs_path, read_json, write_json
from m2_asr.asr.base import build_transcript, wav_duration_s
from m2_asr.asr.models import MODELS, hardware_string
from m7_eval.asr_metrics import load_terms

ROOT = Path(__file__).resolve().parents[1]
OUT = data.OUT
CACHE = Path(os.environ.get("USERPROFILE", Path.home())) / ".maatumitra/runtime/cache/v7"
SEED = 20261121

# ---------------------------------------------------------------- R: orthographic repair
SIGN = "ಾ-ೄೆ-ೈೊ-ೌ"  # dependent vowel signs
_DUP_SIGN = regex.compile(rf"([{SIGN}])\1+")
_SIGN_AFTER_SIGN = regex.compile(rf"([{SIGN}])[{SIGN}]+")
_SIGN_AFTER_VOWEL = regex.compile(rf"([ಅ-ಔ])[{SIGN}್]+")
_SIGN_AT_START = regex.compile(rf"(^|\s)[{SIGN}್]+")
_DUP_VIRAMA = regex.compile("್{2,}")


def repair(text: str) -> str:
    """Make the script well-formed: a vowel sign may follow only a consonant, once."""
    for pat, rep in (
        (_DUP_VIRAMA, "್"),
        (_DUP_SIGN, r"\1"),
        (_SIGN_AFTER_SIGN, r"\1"),
        (_SIGN_AFTER_VOWEL, r"\1"),
        (_SIGN_AT_START, r"\1"),
    ):
        text = pat.sub(rep, text)
    return " ".join(text.split())


# ---------------------------------------------------------------- W: written form
LOANWORDS = {  # Kannada respelling (m1_data.tts_pronounce.WORDS) -> Latin, as the notes write it
    "ಮಿಲಿಗ್ರಾಂ": "mg",
    "ಮಿಲಿಲೀಟರ್": "ml",
    "ಟ್ಯಾಬ್ಲೆಟ್": "tablet",
    "ಇಂಜೆಕ್ಷನ್": "injection",
    "ಫೀವರ್": "fever",
    "ಓಕೆ": "ok",
}
LETTER_UNITS = {"ಎಂಜಿ": "ಎಂ ಜಿ", "ಎಂಎಲ್": "ಎಂ ಎಲ್"}
DOSE_UNITS = {"mg", "ml", "mcg", "ಎಂ"}  # after W; "ಎಂ" starts "ಎಂ ಜಿ" / "ಎಂ ಎಲ್"


def _number_table() -> dict[tuple[str, ...], str]:
    table = {}
    for n in list(range(1, 10000)) + [float(h) for h in data.HALVES]:
        key = str(n)
        try:
            table[tuple(data.number_words(key).split())] = key
        except KeyError:
            continue
    return table


NUMBERS = _number_table()
LONGEST = max(len(k) for k in NUMBERS)


def written_form(text: str) -> str:
    words = text.split()
    words = [LOANWORDS.get(w, LETTER_UNITS.get(w, w)) for w in words]
    words = " ".join(words).split()
    out, i = [], 0
    while i < len(words):
        for n in range(min(LONGEST, len(words) - i), 0, -1):
            key = tuple(words[i : i + n])
            if key in NUMBERS and i + n < len(words) and words[i + n] in DOSE_UNITS:
                out.append(NUMBERS[key])
                i += n
                break
        else:
            out.append(words[i])
            i += 1
    return " ".join(out)


# ---------------------------------------------------------------- configurations
LM_GRID = {"lm_a03_b10": (0.3, 1.0), "lm_a05_b15": (0.5, 1.5), "lm_a08_b20": (0.8, 2.0),
           "lm_a10_b30": (1.0, 3.0),
           # amendment 1 (selection phase, before any confirmation output was inspected):
           # beta >= 1 split words ("ತೆಗೆದು ಕೊಳ್ಳಿ"); weaker LM, no insertion bonus
           "lm_a02_b00": (0.2, 0.0), "lm_a03_b00": (0.3, 0.0), "lm_a05_b05": (0.5, 0.5)}  # fmt: skip
CONFIGS = {
    "v6_text": ("greedy", None, False, False),
    "greedy_R": ("greedy", None, True, False),
    "greedy_RW": ("greedy", None, True, True),
    "beam_R": ("beam", None, True, False),  # amendment 1: beam search, no LM, no hotwords
    "beam_RW": ("beam", None, True, True),
    **{f"{k}_R": ("lm", k, True, False) for k in LM_GRID},
    **{f"{k}_RW": ("lm", k, True, True) for k in LM_GRID},
}


def settings(name: str) -> dict:
    method, lm, rep, wf = CONFIGS[name]
    s = {
        "acoustic": "IndicConformer 600M Kannada CTC int8 (same as v6)",
        "decoder": method,
        "fix_a": True,
        "repair": rep,
        "written_form": wf,
    }
    if method == "beam":
        s |= {"ctc_beam_decoder": "0.2.0", **v4.BEAM}
    if lm:
        a, b = LM_GRID[lm]
        s |= {"ctc_beam_decoder": "0.2.0", **v4.BEAM, "kenlm_arpa": ARPA.name, "alpha": a,
              "beta": b, "lm_source": "kn Wikipedia 20231101, sha256 48cf7050"}  # fmt: skip
    return s


# ---------------------------------------------------------------- data
def entries(phase: str) -> list[dict]:
    plan = read_json(OUT / "data_plan.json")
    audio = read_json(OUT / "audio.json")["rows"]
    convs = plan[f"{phase}_conversations"]
    out = []
    for conv in convs:
        for variant in plan["variants"]:
            path = data.wav_path(conv, variant)
            ref = ROOT / f"data/transcripts/gold/{conv}__gold.json"
            out.append(
                {
                    "id": f"{conv}__v7audio__{variant}",
                    "conversation": conv,
                    "phase": phase,
                    "variant": variant,
                    "audio_file": path.relative_to(ROOT).as_posix(),
                    "audio_sha256": audio[conv][variant],
                    "reference_file": ref.relative_to(ROOT).as_posix(),
                    "reference_sha256": checksum(ref),
                }
            )
    for control in ("silence", "noise"):
        path = ROOT / f"results/v2/asr_dev/audio/control-{control}.wav"
        out.append(
            {
                "id": f"control-{control}",
                "conversation": f"control-{control}",
                "phase": phase,
                "variant": "non_speech",
                "audio_file": path.relative_to(ROOT).as_posix(),
                "audio_sha256": checksum(path),
                "reference_file": None,
                "reference_sha256": None,
            }
        )
    return out


class Engine:
    """Acoustic log-probs (cached per clip and audio hash) and the decoders."""

    def __init__(self):
        self.acoustic = v4.Acoustic()
        self.acoustic.log_probs(np.zeros(16000, dtype=np.float32))  # sets the column mask
        self.hardware = hardware_string("int8 ONNX", self.acoustic.cpu_threads)
        self.terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
        self.vocab = v5.vocabularies()["v34"]
        self.weight = v5.GRID["v34_w20_a"][2]
        self._plain = None
        self._lm = {}

    def log_probs(self, entry: dict) -> tuple[np.ndarray | None, float]:
        path = ROOT / entry["audio_file"]
        if checksum(fs_path(path)) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        cache = CACHE / f"{entry['id']}.{entry['audio_sha256'][:16]}.npy"
        start = time.perf_counter()
        if cache.is_file():
            lp = np.load(cache)
            return (None if lp.size == 0 else lp), 0.0
        samples, speech = v4.load_audio(fs_path(path))
        lp = self.acoustic.log_probs(samples) if speech else None
        ms = (time.perf_counter() - start) * 1000
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.save(cache, lp if lp is not None else np.zeros(0, dtype=np.float32))
        return lp, ms

    def decoder(self, lm: str | None):
        from ctc_beam_decoder import build_ctcdecoder

        labels = self.acoustic.labels()
        if lm is None:
            if self._plain is None:
                self._plain = build_ctcdecoder(labels)
            d = self._plain
        else:
            if lm not in self._lm:
                a, b = LM_GRID[lm]
                self._lm = {
                    lm: build_ctcdecoder(labels, kenlm_model_path=str(ARPA), alpha=a, beta=b)
                }
            d = self._lm[lm]
        if d.n_columns != len(labels) or labels[d.blank_id] != "":
            raise ValueError("Decoder vocabulary does not line up with the model columns")
        return d

    def text(self, name: str, lp: np.ndarray | None) -> str:
        if lp is None:
            return ""
        method, lm, rep, wf = CONFIGS[name]
        if method == "greedy":
            t = v5.fix_a(v4.greedy(lp, self.acoustic.labels()))
        elif method == "beam":
            t = v5.fix_a(self.decoder(None).decode(lp, **v4.BEAM))
        else:
            t = v5.fix_a(self.decoder(lm).decode(lp, **v4.BEAM))
        if rep:
            t = repair(t)
        if wf:
            t = written_form(t)
        return t

    def biased(self, lp) -> str:
        if lp is None:
            return ""
        return v5.fix_a(
            self.decoder(None).decode(
                lp, **v4.BEAM, hotwords=self.vocab, hotword_weight=self.weight
            )
        )


def run(names: list[str], phase: str, folder: str) -> None:
    eng = Engine()
    todo = entries(phase)
    # group by LM so each 450 MB ARPA is loaded once
    for name in sorted(names, key=lambda n: (CONFIGS[n][1] or "", n)):
        out_dir = OUT / folder / name
        for entry in todo:
            output = out_dir / f"{entry['id']}.json"
            if fs_path(output).is_file():
                prev = read_json(output)
                if prev["input"] != entry or prev["settings"] != settings(name):
                    raise ValueError(f"Existing output differs: {output}")
                continue
            lp, acoustic_ms = eng.log_probs(entry)
            start = time.perf_counter()
            text = eng.text(name, lp)
            biased = eng.biased(lp)
            ms = acoustic_ms + (time.perf_counter() - start) * 1000
            transcript = build_transcript(
                entry["id"], "tts", v4.MODEL, MODELS[v4.MODEL]["revision"], text, ms,
                wav_duration_s(fs_path(ROOT / entry["audio_file"])), eng.hardware,
            )  # fmt: skip
            result = evaluate(entry, transcript, eng.terms)
            sugg = suggest(text, biased, eng.terms)
            write_json(
                {
                    "input": entry,
                    "config": name,
                    "settings": settings(name),
                    **result,
                    "suggestions": sugg,
                    "suggestion_score": score(result["reference_text"], text, sugg, eng.terms),
                },
                output,
            )
        print(f"{folder}/{name} done", flush=True)


def run_baseline(phase: str, folder: str) -> None:
    recognizer = reliability_adapter("baseline")
    base_settings = recognizer.settings()
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    for entry in entries(phase):
        output = OUT / folder / "whisper_baseline" / f"{entry['id']}.json"
        if fs_path(output).is_file():
            continue
        path = ROOT / entry["audio_file"]
        if checksum(fs_path(path)) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        transcript = recognizer.transcribe(fs_path(path), entry["id"], "tts")
        result = evaluate(entry, transcript, terms)
        write_json(
            {"input": entry, "config": "whisper_baseline", "settings": base_settings, **result},
            output,
        )
    print(f"{folder}/whisper_baseline done", flush=True)


def totals(folder: Path) -> dict:
    rows = v5.load(folder)
    t = v4.totals(rows)
    speech = [r for r in rows if r["input"]["variant"] != "non_speech"]
    we = sum(r["metrics"]["word_edits_nopunct"] for r in speech)
    wn = sum(r["metrics"]["ref_words_nopunct"] for r in speech)
    t["wer_nopunct"] = we / wn
    if speech and "suggestion_score" in speech[0]:
        t["suggestions"] = {
            k: sum(r["suggestion_score"][k] for r in speech)
            for k in ("missed_mentions", "suggestions", "correct", "wrong")
        }
    return t


def summarise(folder: str) -> Path:
    base = OUT / folder
    report = {p.name: totals(p) for p in sorted(fs_path(base).iterdir()) if p.is_dir()}
    out = OUT / f"{folder}_summary.json"
    write_json(report, out)
    return out


def guards_ok(t: dict, ref: dict) -> bool:
    """The selection rule's guards (PROTOCOL.md), config totals t vs v6 text totals ref."""
    return (
        t["drug"]["extra"] <= ref["drug"]["extra"]
        and t["false_medication_entries"] <= ref["false_medication_entries"]
        and all(t[c]["hits"] >= ref[c]["hits"] for c in ("number", "unit", "negation"))
        and t["negation"]["extra"] <= ref["negation"]["extra"] + 1
        and t["control_nonempty"] == 0
    )


def freeze() -> Path:
    report = read_json(OUT / "selection_summary.json")
    ref = report["v6_text"]
    ok = [n for n in CONFIGS if n in report and n != "v6_text" and guards_ok(report[n], ref)]

    def simplicity(n):
        method, lm, rep, wf = CONFIGS[n]
        return (["greedy", "beam", "lm"].index(method), LM_GRID[lm][0] if lm else 0, wf, rep)

    best = min(ok, key=lambda n: (round(report[n]["wer_nopunct"], 6), simplicity(n)))
    out = OUT / "frozen.json"
    write_json({"config": best, "settings": settings(best), "eligible": sorted(ok)}, out)
    return out


def _conv_rate(rows: list[dict], edits: str, total: str) -> dict:
    by: dict[str, list[float]] = {}
    for r in rows:
        if r["input"]["variant"] == "non_speech":
            continue
        m = r["metrics"]
        by.setdefault(r["input"]["conversation"], []).append(m[edits] / m[total])
    return {k: sum(v) / len(v) for k, v in by.items()}


def confirm() -> Path:
    from m7_eval.stats import paired_bootstrap, wilson

    frozen = read_json(OUT / "frozen.json")["config"]
    method, lm, rep, _wf = CONFIGS[frozen]
    no_w = next((n for n, c in CONFIGS.items() if c == (method, lm, rep, False)), frozen)
    expected = {e["id"] for e in entries("confirmation")}
    names = ["v6_text", frozen, no_w, "whisper_baseline"]
    rows = {n: v5.load(OUT / "confirmation" / n) for n in dict.fromkeys(names)}
    for n, r in rows.items():
        if {x["input"]["id"] for x in r} != expected:
            raise ValueError(f"{n}: confirmation outputs incomplete")
    totals_ = {n: totals(OUT / "confirmation" / n) for n in rows}

    def paired(a: str, b: str, edits: str, total: str) -> dict:
        x, y = _conv_rate(rows[a], edits, total), _conv_rate(rows[b], edits, total)
        keys = sorted(x)
        return paired_bootstrap(
            [x[k] for k in keys], [y[k] for k in keys], SEED, n_resamples=10_000
        )

    wer_f = paired(frozen, "v6_text", "word_edits_nopunct", "ref_words_nopunct")
    wer_nw = paired(no_w, "v6_text", "word_edits_nopunct", "ref_words_nopunct")
    cer_f = paired(frozen, "v6_text", "char_edits", "ref_chars")
    t, b = totals_[frozen], totals_["v6_text"]
    s = t["suggestions"]
    control_sugg = sum(
        len(r["suggestions"]) for r in rows[frozen] if r["input"]["variant"] == "non_speech"
    )
    crit = {
        "1_paired_wer_ci_below_zero": wer_f["ci_hi"] < 0,
        "2_without_written_form_wer_ci_below_zero": wer_nw["ci_hi"] < 0,
        "3_paired_cer_not_worse": cer_f["ci_hi"] < 0.01,
        "4_numbers_units_negation_not_worse": t["number"]["hits"] >= b["number"]["hits"]
        and t["unit"]["hits"] >= b["unit"]["hits"]
        and t["negation"]["hits"] >= b["negation"]["hits"]
        and t["negation"]["extra"] <= b["negation"]["extra"] + 1,
        "5_no_more_drug_extras_or_false_rows": t["drug"]["extra"] <= b["drug"]["extra"]
        and t["false_medication_entries"] <= b["false_medication_entries"],
        "6_controls_empty_and_unsuggested": t["control_nonempty"] == 0 and control_sugg == 0,
        "7_suggestions_coverage_and_precision": s["missed_mentions"] > 0
        and s["suggestions"] > 0
        and s["correct"] / s["missed_mentions"] >= 0.30
        and s["correct"] / s["suggestions"] >= 0.75,
    }
    out = OUT / "confirmation_summary.json"
    write_json(
        {
            "frozen": frozen,
            "without_written_form": no_w,
            "totals": totals_,
            "paired_wer_nopunct_frozen_minus_v6": wer_f,
            "paired_wer_nopunct_without_w_minus_v6": wer_nw,
            "paired_cer_frozen_minus_v6": cer_f,
            "paired_wer_nopunct_frozen_minus_whisper": paired(
                frozen, "whisper_baseline", "word_edits_nopunct", "ref_words_nopunct"
            ),
            "suggestion_coverage_wilson95": wilson(s["correct"], s["missed_mentions"]),
            "suggestion_precision_wilson95": wilson(s["correct"], s["suggestions"]),
            "criteria": crit,
            "passed": all(crit.values()),
        },
        out,
    )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--select", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--confirm-run", action="store_true")
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.select:
        run(a.only or list(CONFIGS), "selection", "selection")
        print(summarise("selection"))
    if a.freeze:
        print(freeze())
    if a.baseline:
        run_baseline("confirmation", "confirmation")
    if a.confirm_run:
        frozen = read_json(OUT / "frozen.json")["config"]
        method, lm, rep, wf = CONFIGS[frozen]
        no_w = next((n for n, c in CONFIGS.items() if c == (method, lm, rep, False)), frozen)
        run(list(dict.fromkeys(["v6_text", frozen, no_w])), "confirmation", "confirmation")
    if a.confirm:
        print(confirm())
