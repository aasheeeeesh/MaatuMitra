"""Round v8 (results/v8/PROTOCOL.md): a Wikipedia language model that may NOT touch critical
words.

The text is the beam-search text (no LM) from round v7, except that every region where the
LM-fused decode differs is replaced by the LM words, UNLESS either version of that region
contains a critical token (negation cue, number, unit; the m7 critical-term lists). Those
regions keep the acoustic words. So the LM can fix ordinary words ("ಮಾತ್ರರೆ" spelling, split
words, drug names) but can never add, remove or change a negation, number or unit.

    uv run python -m integration.asr_v8 --plan          # data plan (once)
    uv run python -m integration.asr_v8 --build         # synthesise new confirmation audio
    uv run python -m integration.asr_v8 --select        # grid on the selection clips
    uv run python -m integration.asr_v8 --freeze
    uv run python -m integration.asr_v8 --confirm-run   # frozen config, v6 text, Whisper
    uv run python -m integration.asr_v8 --confirm
"""

from __future__ import annotations

import argparse
import difflib
import random
import time
from pathlib import Path

from integration import asr_v7 as v7
from integration import asr_v7_data as data
from integration import asr_vocab_bias as v4
from integration import asr_vocab_v5 as v5
from integration.asr_reliability import adapter as reliability_adapter
from integration.asr_reliability import checksum, evaluate
from integration.drug_suggestions import score, suggest
from integration.pipeline import fs_path, read_json, write_json
from m2_asr.asr.base import build_transcript, wav_duration_s
from m2_asr.asr.models import MODELS

ROOT = v7.ROOT
OUT = ROOT / "results/v8"
SEED = 20261122
CONFIRM_N = 40

LM_GRID = {"lm_a05_b05": (0.5, 0.5), "lm_a08_b05": (0.8, 0.5), "lm_a08_b10": (0.8, 1.0)}
v7.LM_GRID.update(LM_GRID)  # the shared Engine looks LM settings up here
CONFIGS = {
    "v6_text": ("greedy", None, False, False),
    "beam_RW": ("beam", None, True, True),  # v7's frozen configuration, for reference
    **{f"protected_{k}_R": ("protected", k, True, False) for k in LM_GRID},
    **{f"protected_{k}_RW": ("protected", k, True, True) for k in LM_GRID},
}


# ---------------------------------------------------------------- data
def make_plan() -> dict:
    v7_plan = read_json(data.OUT / "data_plan.json")
    used = sorted(v7_plan["selection_conversations"] + v7_plan["confirmation_conversations"])
    index = (ROOT / "data/audio_index/tts_index.jsonl").read_text(encoding="utf-8").splitlines()
    ever = {line.split('"conv_id": "')[1].split('"')[0] for line in index if '"dev"' in line}
    fresh = [c for c in data._dev() if c not in ever and c not in used]
    rng = random.Random(SEED)  # noqa: S311 (reproducible sampling, not security)
    by_cat: dict[str, list[str]] = {}
    for c in fresh:
        by_cat.setdefault(c.split("-")[1][0], []).append(c)
    for v in by_cat.values():
        rng.shuffle(v)
    pick: list[str] = []
    while len(pick) < CONFIRM_N and any(by_cat.values()):
        for cat in sorted(by_cat):
            if by_cat[cat] and len(pick) < CONFIRM_N:
                pick.append(by_cat[cat].pop())
    return {
        "seed": SEED,
        "selection_conversations": used,
        "confirmation_conversations": sorted(pick),
        "never_recognized_pool": len(fresh),
        "variants": ["clean", "white_snr10"],
        "tts": "same recipe as round v7 (integration/asr_v7_data.py), digits spoken",
    }


def build(log=print) -> Path:
    import hashlib

    from m1_data import audio_dsp as dsp
    from m1_data.audio_build import AUDIO_SEED, GAP_S, PEAK, _turn_seed
    from m1_data.split import seed_int
    from m1_data.tts_model import MmsKannada
    from m1_data.tts_pronounce import build_table

    plan = read_json(OUT / "data_plan.json")
    table = build_table(ROOT / "data/lexicon/drugs.csv")
    manifest = OUT / "audio.json"
    rows = read_json(manifest)["rows"] if fs_path(manifest).is_file() else {}
    synth = None
    for n, conv in enumerate(plan["confirmation_conversations"], 1):
        if conv in rows:
            continue
        gold = read_json(ROOT / f"data/gold/{conv}.json")
        texts = [data.speakable(t["text"], table) for t in gold["turns"]]
        synth = synth or MmsKannada()
        base, _ = dsp.concat_turns(
            [synth(t, _turn_seed(conv, k)) for k, t in enumerate(texts)], GAP_S
        )
        base = dsp.peak_normalise(base, PEAK)
        for variant in ("clean", "white_snr10"):
            p = data.wav_path(conv, variant)
            fs_path(p.parent).mkdir(parents=True, exist_ok=True)
            x = base
            if variant != "clean":
                x = dsp.add_noise(
                    base, "white", 10.0, seed_int(AUDIO_SEED, f"{conv}__mms_kan_base__{variant}")
                )
            dsp.write_wav(fs_path(p), x)
        rows[conv] = {
            "tts_input": texts,
            **{
                v: hashlib.sha256(fs_path(data.wav_path(conv, v)).read_bytes()).hexdigest()
                for v in ("clean", "white_snr10")
            },
        }
        write_json({"plan": "results/v8/data_plan.json", "rows": rows}, manifest)
        log(f"{n}/{len(plan['confirmation_conversations'])} {conv}")
    return manifest


def entries(phase: str) -> list[dict]:
    plan = read_json(OUT / "data_plan.json")
    audio = read_json(data.OUT / "audio.json")["rows"]
    if fs_path(OUT / "audio.json").is_file():
        audio |= read_json(OUT / "audio.json")["rows"]
    out = []
    for conv in plan[f"{phase}_conversations"]:
        for variant in plan["variants"]:
            ref = ROOT / f"data/transcripts/gold/{conv}__gold.json"
            out.append(
                {
                    "id": f"{conv}__v7audio__{variant}",
                    "conversation": conv,
                    "phase": phase,
                    "variant": variant,
                    "audio_file": data.wav_path(conv, variant).relative_to(ROOT).as_posix(),
                    "audio_sha256": audio[conv][variant],
                    "reference_file": ref.relative_to(ROOT).as_posix(),
                    "reference_sha256": checksum(ref),
                }
            )
    controls = [e for e in v7.entries("selection") if e["variant"] == "non_speech"]
    return out + [{**c, "phase": phase} for c in controls]


# ---------------------------------------------------------------- text
def protected(plain: str, lm: str, terms) -> str:
    """LM words, except in differing regions where either side has a critical token."""

    def critical(words: list[str]) -> bool:
        found = terms.extract(" ".join(words))
        return any(found[c] for c in ("negation", "number", "unit"))

    a, b = plain.split(), lm.split()
    out: list[str] = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op != "equal" and (critical(a[a1:a2]) or critical(b[b1:b2])):
            out += a[a1:a2]
        else:
            out += b[b1:b2]
    return " ".join(out)


def settings(name: str) -> dict:
    method, lm, rep, wf = CONFIGS[name]
    if method != "protected":
        return v7.settings(name)
    a, b = LM_GRID[lm]
    return {
        "acoustic": "IndicConformer 600M Kannada CTC int8 (same as v6)",
        "decoder": "beam, regions replaced by LM-fused beam unless critical (negation/number/unit)",
        "fix_a": True,
        "repair": rep,
        "written_form": wf,
        "ctc_beam_decoder": "0.2.0",
        **v4.BEAM,
        "kenlm_arpa": v7.ARPA.name,
        "alpha": a,
        "beta": b,
        "lm_source": "kn Wikipedia 20231101, sha256 48cf7050",
    }


def text(eng: v7.Engine, name: str, lp) -> str:
    method, lm, _rep, wf = CONFIGS[name]
    if method != "protected":
        return eng.text(name, lp) if name in v7.CONFIGS else ""
    if lp is None:
        return ""
    plain = v7.repair(v5.fix_a(eng.decoder(None).decode(lp, **v4.BEAM)))
    fused = v7.repair(v5.fix_a(eng.decoder(lm).decode(lp, **v4.BEAM)))
    t = protected(plain, fused, eng.terms)
    return v7.written_form(t) if wf else t


def run(names: list[str], phase: str) -> None:
    eng = v7.Engine()
    todo = entries(phase)
    for name in sorted(names, key=lambda n: (CONFIGS[n][1] or "", n)):
        for entry in todo:
            output = OUT / phase / name / f"{entry['id']}.json"
            if fs_path(output).is_file():
                prev = read_json(output)
                if prev["input"] != entry or prev["settings"] != settings(name):
                    raise ValueError(f"Existing output differs: {output}")
                continue
            lp, acoustic_ms = eng.log_probs(entry)
            start = time.perf_counter()
            t = text(eng, name, lp)
            biased = eng.biased(lp)
            ms = acoustic_ms + (time.perf_counter() - start) * 1000
            transcript = build_transcript(
                entry["id"], "tts", v4.MODEL, MODELS[v4.MODEL]["revision"], t, ms,
                wav_duration_s(fs_path(ROOT / entry["audio_file"])), eng.hardware,
            )  # fmt: skip
            result = evaluate(entry, transcript, eng.terms)
            sugg = suggest(t, biased, eng.terms)
            write_json(
                {
                    "input": entry,
                    "config": name,
                    "settings": settings(name),
                    **result,
                    "suggestions": sugg,
                    "suggestion_score": score(result["reference_text"], t, sugg, eng.terms),
                },
                output,
            )
        print(f"{phase}/{name} done", flush=True)


def run_baseline() -> None:
    recognizer = reliability_adapter("baseline")
    base_settings = recognizer.settings()
    terms = v7.load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    for entry in entries("confirmation"):
        output = OUT / "confirmation" / "whisper_baseline" / f"{entry['id']}.json"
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
    print("confirmation/whisper_baseline done", flush=True)


# ---------------------------------------------------------------- decisions
def summarise(phase: str) -> Path:
    base = OUT / phase
    report = {p.name: v7.totals(p) for p in sorted(fs_path(base).iterdir()) if p.is_dir()}
    out = OUT / f"{phase}_summary.json"
    write_json(report, out)
    return out


def freeze() -> Path:
    report = read_json(OUT / "selection_summary.json")
    ref = report["v6_text"]
    ok = [
        n
        for n in CONFIGS
        if n in report and CONFIGS[n][0] == "protected" and v7.guards_ok(report[n], ref)
    ]
    best = min(
        ok,
        key=lambda n: (
            round(report[n]["wer_nopunct"], 6),
            LM_GRID[CONFIGS[n][1]][0],
            CONFIGS[n][3],
        ),
    )
    out = OUT / "frozen.json"
    write_json({"config": best, "settings": settings(best), "eligible": sorted(ok)}, out)
    return out


def without_w(name: str) -> str:
    method, lm, rep, _ = CONFIGS[name]
    return next(n for n, c in CONFIGS.items() if c == (method, lm, rep, False))


def confirm() -> Path:
    from m7_eval.stats import paired_bootstrap, wilson

    frozen = read_json(OUT / "frozen.json")["config"]
    no_w = without_w(frozen)
    expected = {e["id"] for e in entries("confirmation")}
    names = list(dict.fromkeys(["v6_text", frozen, no_w, "beam_RW", "whisper_baseline"]))
    rows = {n: v5.load(OUT / "confirmation" / n) for n in names}
    for n, r in rows.items():
        if {x["input"]["id"] for x in r} != expected:
            raise ValueError(f"{n}: confirmation outputs incomplete")
    tot = {n: v7.totals(OUT / "confirmation" / n) for n in names}

    def paired(a: str, b: str, edits: str, total: str) -> dict:
        x, y = v7._conv_rate(rows[a], edits, total), v7._conv_rate(rows[b], edits, total)
        keys = sorted(x)
        return paired_bootstrap(
            [x[k] for k in keys], [y[k] for k in keys], SEED, n_resamples=10_000
        )

    wer_f = paired(frozen, "v6_text", "word_edits_nopunct", "ref_words_nopunct")
    wer_nw = paired(no_w, "v6_text", "word_edits_nopunct", "ref_words_nopunct")
    cer_f = paired(frozen, "v6_text", "char_edits", "ref_chars")
    t, b = tot[frozen], tot["v6_text"]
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
            "totals": tot,
            "paired_wer_nopunct_frozen_minus_v6": wer_f,
            "paired_wer_nopunct_without_w_minus_v6": wer_nw,
            "paired_cer_frozen_minus_v6": cer_f,
            "paired_wer_primary_frozen_minus_v6": paired(
                frozen, "v6_text", "word_edits", "ref_words"
            ),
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
    for flag in ("plan", "build", "select", "freeze", "confirm-run", "confirm"):
        ap.add_argument(f"--{flag}", action="store_true")
    a = ap.parse_args()
    if a.plan:
        if fs_path(OUT / "data_plan.json").is_file():
            raise SystemExit("data_plan.json exists; the plan is written once")
        write_json(make_plan(), OUT / "data_plan.json")
        print(OUT / "data_plan.json")
    if a.build:
        print(build())
    if a.select:
        run(list(CONFIGS), "selection")
        print(summarise("selection"))
    if a.freeze:
        print(freeze())
    if a.confirm_run:
        frozen = read_json(OUT / "frozen.json")["config"]
        run(list(dict.fromkeys(["v6_text", "beam_RW", frozen, without_w(frozen)])), "confirmation")
        run_baseline()
    if a.confirm:
        print(confirm())
