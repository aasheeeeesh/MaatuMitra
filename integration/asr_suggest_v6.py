"""Round v6 (results/v6/PROTOCOL.md): unbiased IndicConformer text + drug suggestions,
on the 26 reserve DEV conversations, against the current app model. One run, no tuning.

    uv run python -m integration.asr_suggest_v6 --plan       # write the fixed plan once
    uv run python -m integration.asr_suggest_v6 --baseline   # current app model
    uv run python -m integration.asr_suggest_v6 --run        # v6 text + suggestions
    uv run python -m integration.asr_suggest_v6 --confirm    # apply the six criteria
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from integration import asr_vocab_bias as v4
from integration import asr_vocab_v5 as v5
from integration.asr_reliability import adapter as reliability_adapter
from integration.asr_reliability import checksum, evaluate
from integration.drug_suggestions import score, suggest
from integration.pipeline import fs_path, read_json, write_json
from m2_asr.asr.base import build_transcript, wav_duration_s
from m2_asr.asr.guard import DevGuard
from m2_asr.asr.models import MODELS, hardware_string
from m7_eval.asr_metrics import load_terms
from m7_eval.stats import paired_bootstrap, wilson

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v6"
SEED = 20261118
TEXT_CONFIG, SUGGESTION_CONFIG = "greedy_a", "v34_w20_a"
COVERAGE_MIN, PRECISION_MIN = 0.30, 0.75


def make_plan() -> dict:
    v5_plan = read_json(v5.OUT / "plan.json")
    reserve = v5_plan["reserve_conversations"]
    index = [
        json.loads(line)
        for line in (ROOT / "data/audio_index/tts_index.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    regenerated = {
        r["audio_id"]: r for r in read_json(ROOT / "results/v2/audio_regeneration.json")["rows"]
    }
    dev = set((ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())
    used = (
        set(v5_plan["excluded_v4_conversations"])
        | set(v5_plan["selection_conversations"])
        | set(v5_plan["confirmation_conversations"])
    )
    assert set(reserve) <= dev and not set(reserve) & used
    entries = []
    for r in index:
        if (
            r["conv_id"] not in reserve
            or r["voice"] != "mms_kan_base"
            or r["variant"] not in ("clean", "white_snr10")
        ):
            continue
        source = r if fs_path(ROOT / r["file"]).is_file() else regenerated[r["audio_id"]]
        path = ROOT / source["file"]
        DevGuard(ROOT).check(path)
        if checksum(fs_path(path)) != source["sha256"]:
            raise ValueError("Audio changed since its indexed generation")
        reference = ROOT / f"data/transcripts/gold/{r['conv_id']}__gold.json"
        entries.append(
            {
                "id": r["audio_id"],
                "conversation": r["conv_id"],
                "phase": "evaluation",
                "variant": r["variant"],
                "audio_file": path.relative_to(ROOT).as_posix(),
                "audio_sha256": source["sha256"],
                "reference_file": reference.relative_to(ROOT).as_posix(),
                "reference_sha256": checksum(reference),
                "original_audio_sha256": r["sha256"],
            }
        )
    for control in ("silence", "noise"):
        path = ROOT / f"results/v2/asr_dev/audio/control-{control}.wav"
        entries.append(
            {
                "id": f"control-{control}",
                "conversation": f"control-{control}",
                "phase": "evaluation",
                "variant": "non_speech",
                "audio_file": path.relative_to(ROOT).as_posix(),
                "audio_sha256": checksum(path),
                "reference_file": None,
                "reference_sha256": None,
            }
        )
    return {
        "seed": SEED,
        "protocol_sha256": checksum(OUT / "PROTOCOL.md"),
        "conversations": sorted(reserve),
        "excluded_conversations": sorted(used),
        "suggestion_vocabulary": v5.vocabularies()["v34"],
        "entries": sorted(entries, key=lambda e: e["id"]),
    }


def settings() -> dict:
    return {
        "text": v5.settings_for(TEXT_CONFIG),
        "suggestions_from": v5.settings_for(SUGGESTION_CONFIG),
        "suggestion_rule": "difflib word alignment; drug names in the biased decode absent "
        "from the aligned plain words; never written into text or record",
    }


def entries() -> list[dict]:
    plan = read_json(OUT / "plan.json")
    if plan["suggestion_vocabulary"] != v5.vocabularies()["v34"]:
        raise ValueError("Drug vocabulary changed since the plan was written")
    return plan["entries"]


def _existing(path: Path, entry: dict, config_settings: dict) -> bool:
    if not fs_path(path).is_file():
        return False
    previous = read_json(path)
    if previous["input"] != entry or previous["settings"] != config_settings:
        raise ValueError(f"Existing output differs in input or settings: {path}")
    return True


def run() -> Path:
    from ctc_beam_decoder import build_ctcdecoder

    acoustic = v4.Acoustic()
    vocab = v5.vocabularies()["v34"]
    _, _, weight = v5.GRID[SUGGESTION_CONFIG]
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    hardware = hardware_string("int8 ONNX", acoustic.cpu_threads)
    decoder = None
    for entry in entries():
        output = OUT / "v6" / f"{entry['id']}.json"
        if _existing(output, entry, settings()):
            continue
        path = ROOT / entry["audio_file"]
        if checksum(fs_path(path)) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        start = time.perf_counter()
        samples, speech = v4.load_audio(fs_path(path))
        lp = acoustic.log_probs(samples) if speech else None
        if decoder is None and acoustic.kept is not None:
            labels = acoustic.labels()
            decoder = build_ctcdecoder(labels)
            if decoder.n_columns != len(labels) or labels[decoder.blank_id] != "":
                raise ValueError("Decoder vocabulary does not line up with the model columns")
        if lp is None:
            plain = biased = ""
        else:
            plain = v5.fix_a(v4.greedy(lp, acoustic.labels()))
            biased = v5.fix_a(decoder.decode(lp, **v4.BEAM, hotwords=vocab, hotword_weight=weight))
        suggestions = suggest(plain, biased, terms)
        transcript = build_transcript(
            entry["id"],
            "tts",
            v4.MODEL,
            MODELS[v4.MODEL]["revision"],
            plain,
            (time.perf_counter() - start) * 1000,
            wav_duration_s(fs_path(path)),
            hardware,
        )
        result = evaluate(entry, transcript, terms)
        if result["transcript"]["text"] != plain:
            raise AssertionError("Suggestions must never change the recognized text")
        write_json(
            {
                "input": entry,
                "config": "v6",
                "settings": settings(),
                **result,
                "biased_text_not_used_in_record": biased,
                "suggestions": suggestions,
                "suggestion_score": score(result["reference_text"], plain, suggestions, terms),
            },
            output,
        )
        print(f"v6: {entry['id']}", flush=True)
    return OUT / "v6"


def run_baseline() -> Path:
    recognizer = reliability_adapter("baseline")
    base_settings = recognizer.settings()
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    for entry in entries():
        output = OUT / "baseline" / f"{entry['id']}.json"
        if _existing(output, entry, base_settings):
            continue
        path = ROOT / entry["audio_file"]
        if checksum(fs_path(path)) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        transcript = recognizer.transcribe(fs_path(path), entry["id"], "tts")
        result = evaluate(entry, transcript, terms)
        write_json(
            {"input": entry, "config": "baseline", "settings": base_settings, **result}, output
        )
        print(f"baseline: {entry['id']}", flush=True)
    return OUT / "baseline"


def criteria(base: dict, text: dict, cer_ci_hi: float, sugg: dict, control_sugg: int) -> dict:
    """The six criteria of results/v6/PROTOCOL.md."""
    return {
        "1_paired_cer_ci_below_zero": cer_ci_hi < 0,
        "2_numbers_and_negation_not_worse": text["number"]["hits"] >= base["number"]["hits"]
        and text["negation"]["hits"] >= base["negation"]["hits"],
        "3_no_invented_drugs_in_record": text["drug"]["extra"] <= base["drug"]["extra"] + 1
        and text["false_medication_entries"] <= base["false_medication_entries"] + 1,
        "4_controls_empty_and_unsuggested": text["control_nonempty"] == 0 and control_sugg == 0,
        "5_suggestion_coverage_ge_0.30": sugg["missed_mentions"] > 0
        and sugg["correct"] / sugg["missed_mentions"] >= COVERAGE_MIN,
        "6_suggestion_precision_ge_0.75": sugg["suggestions"] > 0
        and sugg["correct"] / sugg["suggestions"] >= PRECISION_MIN,
    }


def confirm() -> Path:
    expected = {e["id"] for e in entries()}
    rows = {"baseline": v5.load(OUT / "baseline"), "v6": v5.load(OUT / "v6")}
    for system, r in rows.items():
        if {x["input"]["id"] for x in r} != expected:
            raise ValueError(f"{system}: outputs incomplete")
    report = {system: v4.totals(r) for system, r in rows.items()}
    b, t = v4.conversation_cer(rows["baseline"]), v4.conversation_cer(rows["v6"])
    keys = sorted(b)
    paired = paired_bootstrap([t[k] for k in keys], [b[k] for k in keys], SEED)
    speech = [r for r in rows["v6"] if r["input"]["variant"] != "non_speech"]
    sugg = {
        k: sum(r["suggestion_score"][k] for r in speech)
        for k in ("missed_mentions", "suggestions", "correct", "wrong")
    }
    control_sugg = sum(len(r["suggestions"]) for r in rows["v6"] if r not in speech)
    sugg["coverage"] = (
        sugg["correct"] / sugg["missed_mentions"] if sugg["missed_mentions"] else None
    )
    sugg["coverage_wilson95"] = wilson(sugg["correct"], sugg["missed_mentions"])
    sugg["precision"] = sugg["correct"] / sugg["suggestions"] if sugg["suggestions"] else None
    sugg["precision_wilson95"] = wilson(sugg["correct"], sugg["suggestions"])
    wrong = [
        {
            "clip": r["input"]["id"],
            "wrong_drugs": r["suggestion_score"]["wrong_drugs"],
            "spoken": sorted(
                set(
                    load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml").extract(
                        r["reference_text"]
                    )["drug"]
                )
            ),
        }
        for r in speech
        if r["suggestion_score"]["wrong"]
    ]
    result = criteria(report["baseline"], report["v6"], paired["ci_hi"], sugg, control_sugg)
    write_json(
        {
            "protocol_sha256": checksum(OUT / "PROTOCOL.md"),
            "plan_sha256": checksum(OUT / "plan.json"),
            "report": report,
            "paired_conversation_cer": {
                "unit": "conversation, mean of clean and noisy CER",
                "difference": "v6 text minus current app model",
                "n": len(keys),
                **paired,
            },
            "suggestions": sugg,
            "control_suggestions": control_sugg,
            "wrong_suggestions": wrong,
            "criteria": result,
            "adopt_v6_design": all(result.values()),
        },
        OUT / "summary.json",
    )
    return OUT / "summary.json"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if args.plan:
        if (OUT / "plan.json").exists():
            raise SystemExit("v6 plan already exists; it is never replaced")
        write_json(make_plan(), OUT / "plan.json")
        print(OUT / "plan.json")
    elif args.baseline:
        print(run_baseline())
    elif args.run:
        print(run())
    elif args.confirm:
        print(confirm())
