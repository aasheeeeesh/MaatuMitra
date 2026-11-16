"""Pre-registered drug-vocabulary CTC decoding experiment (results/v4/vocab/PROTOCOL.md).

IndicConformer's model outputs are computed ONCE per clip and shared by every decoder:
greedy, plain beam search, and beam search biased toward a fixed drug list (V6 or V34) at
several weights. Only the decoder varies. Selection-phase DEV clips only.

    uv run python -m integration.asr_vocab_bias            # decode + score + decide
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np

from integration.asr_reliability import OUT as PLAN_DIR
from integration.asr_reliability import candidate_dir, checksum, evaluate
from integration.pipeline import fs_path, read_json, write_json
from m2_asr.asr.base import build_transcript, wav_duration_s
from m2_asr.asr.models import MODELS, hardware_string
from m7_eval.asr_metrics import CLASSES, load_terms

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v4/vocab"
MODEL = "indicconformer-kannada-int8"
BEAM = {"beam_width": 128, "token_min_logp": -12.0, "beam_prune_logp": -15.0}
WEIGHTS = (3, 6, 10, 15, 20)
V6_DRUGS = ("amoxicillin", "azithromycin", "cefixime", "metronidazole", "paracetamol", "ibuprofen")
BLANK = "<blk>"


def vocabularies() -> dict[str, list[str]]:
    """The two fixed lists from the protocol. Built from the lexicon only, never from a
    recording or its reference."""
    with (ROOT / "data/lexicon/drugs.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    v6 = [r["kn_primary"] for r in rows if r["generic_en"] in V6_DRUGS]
    v34 = list(dict.fromkeys(r["kn_primary"] for r in rows if r["kn_primary"].strip()))
    assert len(v6) == len(V6_DRUGS)
    return {"v6": v6, "v34": v34}


def configs() -> dict[str, tuple[str, str | None, float | None]]:
    out = {"greedy": ("greedy", None, None), "beam": ("beam", None, None)}
    for vocab in ("v6", "v34"):
        for weight in WEIGHTS:
            out[f"{vocab}_w{weight}"] = ("beam", vocab, float(weight))
    return out


class Acoustic:
    """IndicConformer ONNX run directly: nemo80 features -> log-probabilities over the
    model's finite (Kannada + blank) columns."""

    def __init__(self, cpu_threads: int = 2):
        import onnxruntime
        from onnx_asr.preprocessors.numpy_preprocessor import NemoPreprocessorNumpy

        directory = candidate_dir(MODEL)
        weights = directory / MODELS[MODEL]["weights"]
        if checksum(weights) != MODELS[MODEL]["sha256"]:
            raise ValueError("IndicConformer weights do not match the pinned SHA-256")
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = cpu_threads
        options.inter_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(weights), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.features = NemoPreprocessorNumpy("nemo80")
        lines = (directory / "indicconformer-tokens.txt").read_text(encoding="utf-8").splitlines()
        self.tokens = [line.rsplit(" ", 1)[0] for line in lines]
        self.cpu_threads = cpu_threads
        self.kept: np.ndarray | None = None

    def log_probs(self, samples: np.ndarray) -> np.ndarray:
        wave = samples.astype(np.float32)[None, :]
        feats, lens = self.features(wave, np.array([wave.shape[1]], dtype=np.int64))
        (out,) = self.session.run(
            ["logprobs"], {"audio_signal": feats.astype(np.float32), "length": lens}
        )
        lp = out[0]
        finite = np.isfinite(lp).all(axis=0)
        if self.kept is None:
            self.kept = np.flatnonzero(finite)
        elif not np.array_equal(self.kept, np.flatnonzero(finite)):
            raise ValueError("The model's Kannada mask changed between clips")
        return lp[:, self.kept]

    def labels(self) -> list[str]:
        """Decoder labels for the kept columns: blank -> "" (pyctcdecode convention)."""
        return ["" if self.tokens[i] == BLANK else self.tokens[i] for i in self.kept]


def greedy(lp: np.ndarray, labels: list[str]) -> str:
    best = lp.argmax(axis=1)
    pieces, previous = [], None
    for index in best:
        if index != previous and labels[index] != "":
            pieces.append(labels[index])
        previous = index
    return "".join(pieces).replace("▁", " ").strip()


def load_audio(path: Path) -> tuple[np.ndarray, bool]:
    """Same decoding and non-speech guard as the existing adapters."""
    from faster_whisper.audio import decode_audio
    from faster_whisper.vad import get_speech_timestamps

    samples = decode_audio(str(path), sampling_rate=16000)
    return samples, bool(get_speech_timestamps(samples))


def settings_for(name: str) -> dict:
    method, vocab_name, weight = configs()[name]
    return {
        "language": "kn",
        "features": "onnx_asr 0.12.0 NemoPreprocessorNumpy('nemo80')",
        "decoder": method,
        **({} if method == "greedy" else {"ctc_beam_decoder": "0.2.0", **BEAM}),
        "vocabulary": vocab_name,
        "hotword_weight": weight,
        "non_speech_guard": True,
        "vad_trimming": False,
    }


def frozen_config() -> str:
    """The frozen configuration, refusing if anything it depends on has changed since."""
    frozen = json.loads((OUT / "frozen.json").read_text(encoding="utf-8"))
    name = frozen["frozen_config"]
    method, vocab_name, weight = configs()[name]
    current = {"method": method, **BEAM, "hotword_weight": weight}
    if frozen["decoder"] != current or frozen["vocabulary"] != vocab_name:
        raise ValueError("Decoder settings differ from frozen.json")
    if frozen["vocabulary_terms"] != vocabularies()[vocab_name]:
        raise ValueError("Drug vocabulary differs from frozen.json")
    if frozen["model"] != MODELS[MODEL]:
        raise ValueError("Model pin differs from frozen.json")
    return name


def run(phase: str = "selection") -> Path:
    """Selection: every configuration. Confirmation: only the frozen configuration plus the
    secondary greedy decode, from the same model outputs. Never overwrites: an output that
    already exists is kept only if its input and settings are identical, else it refuses
    (so an interrupted run resumes with exactly the same settings)."""
    from ctc_beam_decoder import build_ctcdecoder

    names = list(configs()) if phase == "selection" else ["greedy", frozen_config()]
    plan = json.loads((PLAN_DIR / "plan.json").read_text(encoding="utf-8"))
    entries = [e for e in plan["entries"] if e["phase"] == phase]
    acoustic = Acoustic()
    vocab = vocabularies()
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    decoder = None
    hardware = hardware_string("int8 ONNX", acoustic.cpu_threads)
    for entry in entries:
        path = ROOT / entry["audio_file"]
        if checksum(path) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        todo = []
        for name in names:
            output = OUT / phase / name / f"{entry['id']}.json"
            if fs_path(output).is_file():
                previous = read_json(output)
                if previous["input"] != entry or previous["settings"] != settings_for(name):
                    raise ValueError(f"Existing output differs in input or settings: {output}")
            else:
                todo.append(name)
        if not todo:
            print(f"kept existing {entry['id']}", flush=True)
            continue
        start = time.perf_counter()
        samples, speech = load_audio(path)
        lp = acoustic.log_probs(samples) if speech else None
        acoustic_ms = (time.perf_counter() - start) * 1000
        if decoder is None and acoustic.kept is not None:
            labels = acoustic.labels()
            decoder = build_ctcdecoder(labels)
            if decoder.n_columns != len(labels) or labels[decoder.blank_id] != "":
                raise ValueError("Decoder vocabulary does not line up with the model columns")
        for name in todo:
            method, vocab_name, weight = configs()[name]
            t0 = time.perf_counter()
            if lp is None:
                text = ""
            elif method == "greedy":
                text = greedy(lp, acoustic.labels())
            else:
                text = decoder.decode(
                    lp,
                    **BEAM,
                    hotwords=vocab[vocab_name] if vocab_name else None,
                    hotword_weight=weight if weight is not None else 0.0,
                )
            settings = settings_for(name)
            transcript = build_transcript(
                entry["id"],
                "tts",
                MODEL,
                MODELS[MODEL]["revision"],
                text,
                acoustic_ms + (time.perf_counter() - t0) * 1000,
                wav_duration_s(path),
                hardware,
            )
            result = evaluate(entry, transcript, terms)
            write_json(
                {"input": entry, "config": name, "settings": settings, **result},
                OUT / phase / name / f"{entry['id']}.json",
            )
        print(f"decoded {entry['id']}", flush=True)
    return summarise() if phase == "selection" else OUT / phase


def totals(rows: list[dict]) -> dict:
    speech = [r for r in rows if r["input"]["variant"] != "non_speech"]
    controls = [r for r in rows if r["input"]["variant"] == "non_speech"]
    t = {k: sum(r["metrics"][k] for r in speech) for k in ("char_edits", "ref_chars")}
    t |= {k: sum(r["metrics"][k] for r in speech) for k in ("word_edits", "ref_words")}
    fields = Counter()
    missing_entries = false_entries = 0
    for r in speech:
        for f in r["field_comparison"]:
            fields[f["comparison"]] += 1
            if f["field"].startswith("medication entry: "):
                missing_entries += f["comparison"] == "missing"
                false_entries += f["comparison"] == "extra"
    return {
        "speech_clips": len(speech),
        "cer": t["char_edits"] / t["ref_chars"],
        "wer": t["word_edits"] / t["ref_words"],
        **{
            c: {
                k: sum(r["critical"][c][k] for r in speech)
                for k in ("hits", "reference_mentions", "extra")
            }
            for c in CLASSES
        },
        "control_nonempty": sum(bool(r["transcript"]["text"].strip()) for r in controls),
        "controls": len(controls),
        "medication_entries_missing": missing_entries,
        "false_medication_entries": false_entries,
        "fields": dict(fields),
    }


def decide(
    report: dict[str, dict],
    grid: dict | None = None,
    greedy_name: str = "greedy",
    beam_name: str = "beam",
    prefer_vocab: str = "v34",
) -> dict:
    """The protocol's selection rule, applied mechanically. `grid` maps config name to
    (method, vocabulary, weight); defaults to the v4 grid. v5 passes its own grid and names."""
    grid = configs() if grid is None else grid
    g, b = report[greedy_name], report[beam_name]
    checks = {}
    for name, r in report.items():
        if name in (greedy_name, beam_name):
            continue
        checks[name] = {
            "controls_empty": r["control_nonempty"] == 0,
            "drug_extras_le_1": r["drug"]["extra"] <= 1,
            "false_entries_le_beam_plus_1": r["false_medication_entries"]
            <= b["false_medication_entries"] + 1,
            "cer_le_greedy_plus_0.02": r["cer"] <= g["cer"] + 0.02,
            "numbers_and_negation_not_worse": r["number"]["hits"] >= g["number"]["hits"]
            and r["negation"]["hits"] >= g["negation"]["hits"],
        }
    eligible = [n for n, c in checks.items() if all(c.values())]
    order = sorted(
        eligible,
        key=lambda n: (
            -report[n]["drug"]["hits"],
            report[n]["medication_entries_missing"],
            grid[n][2],
            0 if grid[n][1] == prefer_vocab else 1,
        ),
    )
    chosen = order[0] if order else None
    gain = bool(
        chosen
        and report[chosen]["drug"]["hits"] >= g["drug"]["hits"] + 4
        and report[chosen]["medication_entries_missing"] < g["medication_entries_missing"]
    )
    return {
        "eligibility": checks,
        "eligible": eligible,
        "chosen": chosen,
        "passes_gain_gate": gain,
        "outcome": f"carry forward {chosen}"
        if gain
        else "no vocabulary setting is justified on selection; keep greedy",
    }


def summarise() -> Path:
    report = {}
    for name in configs():
        files = sorted(fs_path(OUT / "selection" / name).glob("*.json"))
        rows = [json.loads(f.read_text(encoding="utf-8")) for f in files]
        report[name] = totals(rows)
    decision = decide(report)
    summary = {
        "protocol": "results/v4/vocab/PROTOCOL.md",
        "protocol_sha256": checksum(OUT / "PROTOCOL.md"),
        "plan_sha256": checksum(PLAN_DIR / "plan.json"),
        "vocabularies": {k: len(v) for k, v in vocabularies().items()},
        "vocabulary_sha256": hashlib.sha256(
            json.dumps(vocabularies(), ensure_ascii=False).encode("utf-8")
        ).hexdigest(),
        "report": report,
        "decision": decision,
    }
    write_json(summary, OUT / "summary.json")
    if decision["passes_gain_gate"]:
        name = decision["chosen"]
        method, vocab_name, weight = configs()[name]
        write_json(
            {
                "frozen_config": name,
                "model": MODELS[MODEL],
                "decoder": {"method": method, **BEAM, "hotword_weight": weight},
                "vocabulary": vocab_name,
                "vocabulary_terms": vocabularies()[vocab_name],
                "summary_sha256": checksum(OUT / "summary.json"),
                "note": "Frozen before any confirmation-phase decoding.",
            },
            OUT / "frozen.json",
        )
    return OUT / "summary.json"


BASELINE_CONFIRMATION = ROOT / "results/v4/win/confirmation/baseline"


def conversation_cer(rows: list[dict]) -> dict[str, float]:
    """Per conversation: mean CER of its clean and noisy clip (controls excluded)."""
    by: dict[str, list[float]] = {}
    for r in rows:
        if r["input"]["variant"] != "non_speech":
            by.setdefault(r["input"]["conversation"], []).append(r["metrics"]["cer"])
    return {cid: float(np.mean(v)) for cid, v in by.items()}


def confirmation_criteria(base: dict, cand: dict, cer_ci_hi: float) -> dict[str, bool]:
    """The six deployment criteria of results/v4/vocab/CONFIRMATION.md."""
    return {
        "1_medication_rows_missing_le_0.8x": cand["medication_entries_missing"]
        <= 0.8 * base["medication_entries_missing"],
        "2_no_new_invention_problem": cand["false_medication_entries"]
        <= base["false_medication_entries"] + 1
        and cand["drug"]["extra"] <= 2,
        "3_more_drug_names": cand["drug"]["hits"] > base["drug"]["hits"],
        "4_paired_cer_ci_below_zero": cer_ci_hi < 0,
        "5_numbers_and_negation_not_worse": cand["number"]["hits"] >= base["number"]["hits"]
        and cand["negation"]["hits"] >= base["negation"]["hits"],
        "6_controls_empty": cand["control_nonempty"] == 0,
    }


def confirm() -> Path:
    from m7_eval.stats import paired_bootstrap

    name = frozen_config()

    def load(folder: Path) -> list[dict]:
        return [read_json(f) for f in sorted(fs_path(folder).glob("*.json"))]

    plan = json.loads((PLAN_DIR / "plan.json").read_text(encoding="utf-8"))
    expected = {e["id"] for e in plan["entries"] if e["phase"] == "confirmation"}
    rows = {
        "baseline": load(BASELINE_CONFIRMATION),
        name: load(OUT / "confirmation" / name),
        "greedy": load(OUT / "confirmation" / "greedy"),
    }
    for system, r in rows.items():
        if {x["input"]["id"] for x in r} != expected:
            raise ValueError(f"{system}: confirmation outputs incomplete")
    report = {system: totals(r) for system, r in rows.items()}
    b, c = conversation_cer(rows["baseline"]), conversation_cer(rows[name])
    conversations = sorted(b)
    paired = paired_bootstrap(
        [c[k] for k in conversations], [b[k] for k in conversations], 20261116
    )
    criteria = confirmation_criteria(report["baseline"], report[name], paired["ci_hi"])
    invented = [
        {
            "clip": r["input"]["id"],
            "drug_extra_words": r["critical"]["drug"]["extra"],
            "false_rows": [
                f["field"]
                for f in r["field_comparison"]
                if f["field"].startswith("medication entry: ") and f["comparison"] == "extra"
            ],
        }
        for r in rows[name]
        if r["critical"]["drug"]["extra"]
        or any(
            f["field"].startswith("medication entry: ") and f["comparison"] == "extra"
            for f in r["field_comparison"]
        )
    ]
    summary = {
        "criteria_document": "results/v4/vocab/CONFIRMATION.md",
        "criteria_sha256": checksum(OUT / "CONFIRMATION.md"),
        "frozen_sha256": checksum(OUT / "frozen.json"),
        "candidate": name,
        "report": report,
        "paired_conversation_cer": {
            "unit": "conversation, mean of clean and noisy CER",
            "difference": "candidate minus baseline",
            "n": len(conversations),
            **paired,
        },
        "criteria": criteria,
        "candidate_invented_drug_cases": invented,
        "deploy": all(criteria.values()),
    }
    write_json(summary, OUT / "confirmation_summary.json")
    return OUT / "confirmation_summary.json"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("selection", "confirmation"), default="selection")
    parser.add_argument("--confirm", action="store_true", help="apply CONFIRMATION.md criteria")
    args = parser.parse_args()
    print(confirm() if args.confirm else run(args.phase))
