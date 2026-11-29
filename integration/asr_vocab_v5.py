"""Round v5 (results/v5/PROTOCOL.md): the v4 vocabulary decoder plus two fixes, on DEV
conversations not used in v4. Reuses the v4 model path, scoring, selection rule and the six
deployment criteria unchanged.

    uv run python -m integration.asr_vocab_v5 --plan               # write the fixed plan once
    uv run python -m integration.asr_vocab_v5 --phase selection    # decode + decide + freeze
    uv run python -m integration.asr_vocab_v5 --baseline           # current app model, confirmation
    uv run python -m integration.asr_vocab_v5 --phase confirmation # frozen setting + greedy_a
    uv run python -m integration.asr_vocab_v5 --confirm            # apply the six criteria
"""

from __future__ import annotations

import json
import random
import re
import time
from collections import defaultdict
from pathlib import Path

import regex

from integration import asr_vocab_bias as v4
from integration.asr_reliability import OUT as V4_PLAN_DIR
from integration.asr_reliability import adapter as reliability_adapter
from integration.asr_reliability import checksum, evaluate
from integration.pipeline import fs_path, read_json, write_json
from m2_asr.asr.base import build_transcript, wav_duration_s
from m2_asr.asr.guard import DevGuard
from m2_asr.asr.models import MODELS, hardware_string
from m7_eval.asr_metrics import load_terms
from m7_eval.stats import paired_bootstrap

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v5"
SEED = 20261117
MIN_CLUSTERS = 4
COMBINING = re.compile(r"\s+(?=[ಁ-ಃ಼ಾ-್ೕೖೢೣ])")
GRID = {
    "greedy_a": ("greedy", None, None),
    "beam_a": ("beam", None, None),
    "v34_w20_a": ("beam", "v34", 20.0),
    **{f"v33_w{w}_a": ("beam", "v33", float(w)) for w in (15, 20, 25, 30)},
}


def fix_a(text: str) -> str:
    """Fix A: drop whitespace directly before a Kannada sign that cannot begin a word."""
    return COMBINING.sub("", text)


def clusters(name: str) -> int:
    return len(regex.findall(r"\X", name.replace(" ", "")))


def vocabularies() -> dict[str, list[str]]:
    """V34 is the v4 list unchanged; V33 = Fix B (names under 4 grapheme clusters removed)."""
    v34 = v4.vocabularies()["v34"]
    return {"v34": v34, "v33": [n for n in v34 if clusters(n) >= MIN_CLUSTERS]}


def make_plan() -> dict:
    index = [
        json.loads(line)
        for line in (ROOT / "data/audio_index/tts_index.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    v4_plan = read_json(V4_PLAN_DIR / "plan.json")
    used = set(v4_plan["selection_conversations"]) | set(v4_plan["confirmation_conversations"])
    dev = set((ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())
    pool = sorted(
        {
            r["conv_id"]
            for r in index
            if r["split"] == "dev" and r["voice"] == "mms_kan_base" and r["conv_id"] not in used
        }
    )
    assert set(pool) <= dev
    rng = random.Random(SEED)  # noqa: S311 (reproducible sample selection)
    by_cat: dict[str, list[str]] = defaultdict(list)
    for cid in pool:
        by_cat[cid.split("-")[1][0]].append(cid)
    for cat in sorted(by_cat):
        rng.shuffle(by_cat[cat])

    def take(cat: str) -> str:
        return by_cat[cat].pop()

    def largest() -> list[str]:
        return sorted(by_cat, key=lambda c: (-len(by_cat[c]), c))

    confirmation = [take(c) for c in sorted(by_cat) for _ in range(2)]
    confirmation += [take(c) for c in largest()[:2]]
    selection = [take(c) for c in sorted(by_cat)]
    selection += [take(largest()[0])]
    reserve = sorted(c for cats in by_cat.values() for c in cats)
    assert len(confirmation) == 18 and len(selection) == 9
    assert not set(confirmation) & set(selection)

    regenerated = {
        r["audio_id"]: r for r in read_json(ROOT / "results/v2/audio_regeneration.json")["rows"]
    }
    entries = []
    for phase, chosen in (("selection", selection), ("confirmation", confirmation)):
        for r in index:
            if (
                r["conv_id"] not in chosen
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
                    "phase": phase,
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
                    "phase": phase,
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
        "excluded_v4_conversations": sorted(used),
        "selection_conversations": sorted(selection),
        "confirmation_conversations": sorted(confirmation),
        "reserve_conversations": reserve,
        "vocabularies": vocabularies(),
        "entries": sorted(entries, key=lambda e: (e["phase"], e["id"])),
    }


def settings_for(name: str) -> dict:
    method, vocab_name, weight = GRID[name]
    return {
        "language": "kn",
        "features": "onnx_asr 0.12.0 NemoPreprocessorNumpy('nemo80')",
        "decoder": method,
        **({} if method == "greedy" else {"ctc_beam_decoder": "0.2.0", **v4.BEAM}),
        "vocabulary": vocab_name,
        "hotword_weight": weight,
        "fix_a_rejoin_before_vowel_sign": True,
        "fix_b_min_grapheme_clusters": MIN_CLUSTERS if vocab_name == "v33" else None,
        "non_speech_guard": True,
        "vad_trimming": False,
    }


def plan_entries(phase: str) -> list[dict]:
    plan = read_json(OUT / "plan.json")
    if plan["vocabularies"] != vocabularies():
        raise ValueError("Vocabulary changed since the plan was written")
    return [e for e in plan["entries"] if e["phase"] == phase]


def _keep_or_todo(path: Path, entry: dict, settings: dict) -> bool:
    """True if an identical output already exists (resume); refuse on any difference."""
    if not fs_path(path).is_file():
        return False
    previous = read_json(path)
    if previous["input"] != entry or previous["settings"] != settings:
        raise ValueError(f"Existing output differs in input or settings: {path}")
    return True


def run(phase: str) -> Path:
    from ctc_beam_decoder import build_ctcdecoder

    names = list(GRID) if phase == "selection" else ["greedy_a", frozen_config()]
    entries = plan_entries(phase)
    acoustic = v4.Acoustic()
    vocab = vocabularies()
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    hardware = hardware_string("int8 ONNX", acoustic.cpu_threads)
    decoder = None
    for entry in entries:
        path = ROOT / entry["audio_file"]
        if checksum(fs_path(path)) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        todo = [
            n
            for n in names
            if not _keep_or_todo(OUT / phase / n / f"{entry['id']}.json", entry, settings_for(n))
        ]
        if not todo:
            continue
        start = time.perf_counter()
        samples, speech = v4.load_audio(fs_path(path))
        lp = acoustic.log_probs(samples) if speech else None
        acoustic_ms = (time.perf_counter() - start) * 1000
        if decoder is None and acoustic.kept is not None:
            labels = acoustic.labels()
            decoder = build_ctcdecoder(labels)
            if decoder.n_columns != len(labels) or labels[decoder.blank_id] != "":
                raise ValueError("Decoder vocabulary does not line up with the model columns")
        for name in todo:
            method, vocab_name, weight = GRID[name]
            t0 = time.perf_counter()
            if lp is None:
                text = ""
            elif method == "greedy":
                text = v4.greedy(lp, acoustic.labels())
            else:
                text = decoder.decode(
                    lp,
                    **v4.BEAM,
                    hotwords=vocab[vocab_name] if vocab_name else None,
                    hotword_weight=weight if weight is not None else 0.0,
                )
            transcript = build_transcript(
                entry["id"],
                "tts",
                v4.MODEL,
                MODELS[v4.MODEL]["revision"],
                fix_a(text),
                acoustic_ms + (time.perf_counter() - t0) * 1000,
                wav_duration_s(fs_path(path)),
                hardware,
            )
            result = evaluate(entry, transcript, terms)
            write_json(
                {"input": entry, "config": name, "settings": settings_for(name), **result},
                OUT / phase / name / f"{entry['id']}.json",
            )
        print(f"{phase}: {entry['id']}", flush=True)
    return summarise() if phase == "selection" else OUT / phase


def run_baseline() -> Path:
    """Current app model on the v5 confirmation clips, unchanged (no fixes)."""
    recognizer = reliability_adapter("baseline")
    settings = recognizer.settings()
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    for entry in plan_entries("confirmation"):
        output = OUT / "confirmation" / "baseline" / f"{entry['id']}.json"
        if _keep_or_todo(output, entry, settings):
            continue
        path = ROOT / entry["audio_file"]
        if checksum(fs_path(path)) != entry["audio_sha256"]:
            raise ValueError("Audio hash mismatch before inference")
        transcript = recognizer.transcribe(fs_path(path), entry["id"], "tts")
        result = evaluate(entry, transcript, terms)
        write_json({"input": entry, "config": "baseline", "settings": settings, **result}, output)
        print(f"baseline: {entry['id']}", flush=True)
    return OUT / "confirmation" / "baseline"


def load(folder: Path) -> list[dict]:
    return [read_json(f) for f in sorted(fs_path(folder).glob("*.json"))]


def summarise() -> Path:
    report = {name: v4.totals(load(OUT / "selection" / name)) for name in GRID}
    decision = v4.decide(report, GRID, "greedy_a", "beam_a", prefer_vocab="v33")
    write_json(
        {
            "protocol_sha256": checksum(OUT / "PROTOCOL.md"),
            "plan_sha256": checksum(OUT / "plan.json"),
            "report": report,
            "decision": decision,
        },
        OUT / "summary.json",
    )
    if decision["passes_gain_gate"]:
        name = decision["chosen"]
        write_json(
            {
                "frozen_config": name,
                "settings": settings_for(name),
                "model": MODELS[v4.MODEL],
                "vocabulary_terms": vocabularies()[GRID[name][1]],
                "summary_sha256": checksum(OUT / "summary.json"),
                "note": "Frozen before any v5 confirmation decoding.",
            },
            OUT / "frozen.json",
        )
    return OUT / "summary.json"


def frozen_config() -> str:
    frozen = read_json(OUT / "frozen.json")
    name = frozen["frozen_config"]
    if frozen["settings"] != settings_for(name) or frozen["model"] != MODELS[v4.MODEL]:
        raise ValueError("Settings or model pin differ from results/v5/frozen.json")
    if frozen["vocabulary_terms"] != vocabularies()[GRID[name][1]]:
        raise ValueError("Vocabulary differs from results/v5/frozen.json")
    return name


def confirm() -> Path:
    name = frozen_config()
    expected = {e["id"] for e in plan_entries("confirmation")}
    rows = {
        "baseline": load(OUT / "confirmation" / "baseline"),
        name: load(OUT / "confirmation" / name),
        "greedy_a": load(OUT / "confirmation" / "greedy_a"),
    }
    for system, r in rows.items():
        if {x["input"]["id"] for x in r} != expected:
            raise ValueError(f"{system}: confirmation outputs incomplete")
    report = {system: v4.totals(r) for system, r in rows.items()}
    b, c = v4.conversation_cer(rows["baseline"]), v4.conversation_cer(rows[name])
    keys = sorted(b)
    paired = paired_bootstrap([c[k] for k in keys], [b[k] for k in keys], SEED)
    criteria = v4.confirmation_criteria(report["baseline"], report[name], paired["ci_hi"])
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
    write_json(
        {
            "criteria_document": "results/v5/PROTOCOL.md (six criteria of v4 CONFIRMATION.md)",
            "protocol_sha256": checksum(OUT / "PROTOCOL.md"),
            "frozen_sha256": checksum(OUT / "frozen.json"),
            "candidate": name,
            "report": report,
            "paired_conversation_cer": {
                "unit": "conversation, mean of clean and noisy CER",
                "difference": "candidate minus baseline",
                "n": len(keys),
                **paired,
            },
            "criteria": criteria,
            "candidate_invented_drug_cases": invented,
            "deploy": all(criteria.values()),
        },
        OUT / "confirmation_summary.json",
    )
    return OUT / "confirmation_summary.json"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--phase", choices=("selection", "confirmation"))
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if args.plan:
        if (OUT / "plan.json").exists():
            raise SystemExit("v5 plan already exists; it is never replaced")
        write_json(make_plan(), OUT / "plan.json")
        print(OUT / "plan.json")
    elif args.baseline:
        print(run_baseline())
    elif args.confirm:
        print(confirm())
    elif args.phase:
        print(run(args.phase))
