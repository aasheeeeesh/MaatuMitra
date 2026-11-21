"""Round v7 audio: the same MMS-TTS voice, but numbers written as digits are SPOKEN.

Defect found on 2026-11-21: gold text writes doses as digits ("500 mg", "೫೦೦"). The TTS input
kept those digits, and MMS-TTS turns ASCII digits into a short garbled sound and drops Kannada
digits entirely, so the audio never said the number. In rounds v4-v6, 0 of 30 digit mentions
could be recognised by any model. v7 audio speaks each digit string as Kannada number words
(table below: AI-composed, not native-validated), exactly like tts_pronounce already respells
Latin words for the TTS input only. GOLD TEXT IS NEVER CHANGED.

Everything else is the original recipe (m1_data.audio_build): same per-turn seeds, 0.5 s gaps,
peak 0.5, white noise at SNR 10 dB with the same per-clip seed. Output goes to
results/v7/audio/ (WAVs are git-ignored; every file's SHA-256 is in results/v7/audio.json).

    uv run python -m integration.asr_v7_data --plan     # choose the conversations (once)
    uv run python -m integration.asr_v7_data --build    # synthesise (resumable)
"""

from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

from integration.pipeline import fs_path, read_json, write_json
from m1_data import audio_dsp as dsp
from m1_data.audio_build import AUDIO_SEED, GAP_S, PEAK, _turn_seed
from m1_data.split import seed_int
from m1_data.tts_pronounce import build_table, kannadify

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v7"
AUDIO = OUT / "audio"
SEED = 20261121
CONFIRM_N = 40

ONES = ["", "ಒಂದು", "ಎರಡು", "ಮೂರು", "ನಾಲ್ಕು", "ಐದು", "ಆರು", "ಏಳು", "ಎಂಟು", "ಒಂಬತ್ತು"]
TEENS = {
    10: "ಹತ್ತು", 11: "ಹನ್ನೊಂದು", 12: "ಹನ್ನೆರಡು", 13: "ಹದಿಮೂರು", 14: "ಹದಿನಾಲ್ಕು",
    15: "ಹದಿನೈದು", 16: "ಹದಿನಾರು", 17: "ಹದಿನೇಳು", 18: "ಹದಿನೆಂಟು", 19: "ಹತ್ತೊಂಬತ್ತು",
}  # fmt: skip
TENS = {
    20: "ಇಪ್ಪತ್ತು", 30: "ಮೂವತ್ತು", 40: "ನಲವತ್ತು", 50: "ಐವತ್ತು",
    60: "ಅರವತ್ತು", 70: "ಎಪ್ಪತ್ತು", 80: "ಎಂಬತ್ತು", 90: "ತೊಂಬತ್ತು",
}  # fmt: skip
HUNDREDS = {
    1: ("ನೂರು", "ನೂರ"), 2: ("ಇನ್ನೂರು", "ಇನ್ನೂರ"), 3: ("ಮುನ್ನೂರು", "ಮುನ್ನೂರ"),
    4: ("ನಾನೂರು", "ನಾನೂರ"), 5: ("ಐನೂರು", "ಐನೂರ"), 6: ("ಆರುನೂರು", "ಆರುನೂರ"),
    7: ("ಏಳುನೂರು", "ಏಳುನೂರ"), 8: ("ಎಂಟುನೂರು", "ಎಂಟುನೂರ"), 9: ("ಒಂಬೈನೂರು", "ಒಂಬೈನೂರ"),
}  # fmt: skip
HALVES = {"0.5": "ಅರ್ಧ", "1.5": "ಒಂದೂವರೆ", "2.5": "ಎರಡೂವರೆ", "7.5": "ಏಳೂವರೆ"}
_KN_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")
NUMBER = re.compile(r"[0-9೦-೯]+(?:\.[0-9೦-೯]+)?")


def _below_100(n: int) -> str:
    if n < 10:
        return ONES[n]
    if n in TEENS:
        return TEENS[n]
    if n in TENS:
        return TENS[n]
    raise KeyError(f"no Kannada words for {n}: add it to integration/asr_v7_data.py")


def number_words(digits: str) -> str:
    """'500' -> 'ಐನೂರು', '250' -> 'ಇನ್ನೂರ ಐವತ್ತು', '2.5' -> 'ಎರಡೂವರೆ'. Unknown -> KeyError."""
    s = digits.translate(_KN_DIGITS)
    if s in HALVES:
        return HALVES[s]
    n = int(s)
    if n == 0:
        return "ಸೊನ್ನೆ"
    parts = []
    if n >= 1000:
        k, n = divmod(n, 1000)
        if k > 9:
            raise KeyError(f"no Kannada words for {s}")
        parts.append("ಸಾವಿರ" if k == 1 else f"{ONES[k]} ಸಾವಿರ")
    if n >= 100:
        h, n = divmod(n, 100)
        parts.append(HUNDREDS[h][1 if n else 0])
    if n:
        parts.append(_below_100(n))
    return " ".join(parts)


def speakable(text: str, table: dict[str, str]) -> str:
    """The TTS input for one gold turn: digits spoken, Latin words respelled (tts_pronounce)."""
    return kannadify(NUMBER.sub(lambda m: number_words(m.group()), text), table)


def _dev() -> list[str]:
    return sorted((ROOT / "data/splits/dev.txt").read_text(encoding="utf-8").split())


def make_plan() -> dict:
    """Selection: the 80 DEV conversations already used in rounds v4-v6 (tuning allowed).
    Confirmation: CONFIRM_N DEV conversations never given to any recognizer, drawn with a fixed
    seed, spread evenly over the template categories (letter after 'm1-')."""
    v5_plan = read_json(ROOT / "results/v5/plan.json")
    used = sorted(
        set(v5_plan["excluded_v4_conversations"])
        | set(v5_plan["selection_conversations"])
        | set(v5_plan["confirmation_conversations"])
        | set(v5_plan["reserve_conversations"])
    )
    index = (ROOT / "data/audio_index/tts_index.jsonl").read_text(encoding="utf-8").splitlines()
    ever_recognized = {json.loads(line)["conv_id"] for line in index if '"dev"' in line}
    fresh = [c for c in _dev() if c not in ever_recognized and c not in used]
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
        "tts": "facebook/mms-tts-kan rev 30e3c5d5 (m1_data.tts_model), digits spoken (v7)",
    }


def wav_path(conv: str, variant: str) -> Path:
    return AUDIO / variant / f"{conv}.wav"


def build(log=print) -> Path:
    import hashlib

    from m1_data.tts_model import MmsKannada

    plan = read_json(OUT / "data_plan.json")
    table = build_table(ROOT / "data/lexicon/drugs.csv")
    synth = None
    manifest_path = OUT / "audio.json"
    rows = read_json(manifest_path)["rows"] if fs_path(manifest_path).is_file() else {}
    convs = plan["selection_conversations"] + plan["confirmation_conversations"]
    for n, conv in enumerate(convs, 1):
        if conv in rows:
            continue
        gold = read_json(ROOT / f"data/gold/{conv}.json")
        texts = [speakable(t["text"], table) for t in gold["turns"]]
        if synth is None:
            synth = MmsKannada()
        arrs = [synth(t, _turn_seed(conv, k)) for k, t in enumerate(texts)]
        base, _ = dsp.concat_turns(arrs, GAP_S)
        base = dsp.peak_normalise(base, PEAK)
        clean = wav_path(conv, "clean")
        fs_path(clean.parent).mkdir(parents=True, exist_ok=True)
        dsp.write_wav(fs_path(clean), base)
        noisy = wav_path(conv, "white_snr10")
        fs_path(noisy.parent).mkdir(parents=True, exist_ok=True)
        seed = seed_int(AUDIO_SEED, f"{conv}__mms_kan_base__white_snr10")
        dsp.write_wav(fs_path(noisy), dsp.add_noise(base, "white", 10.0, seed))
        rows[conv] = {
            "tts_input": texts,
            **{
                v: hashlib.sha256(fs_path(wav_path(conv, v)).read_bytes()).hexdigest()
                for v in ("clean", "white_snr10")
            },
        }
        write_json({"plan": "results/v7/data_plan.json", "rows": rows}, manifest_path)
        log(f"{n}/{len(convs)} {conv}")
    return manifest_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()
    if a.plan:
        if fs_path(OUT / "data_plan.json").is_file():
            raise SystemExit("data_plan.json exists; the plan is written once")
        print(write_json(make_plan(), OUT / "data_plan.json") or OUT / "data_plan.json")
    if a.build:
        print(build())
