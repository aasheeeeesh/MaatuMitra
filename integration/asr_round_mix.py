"""Why word error differs between rounds v4, v5 and v6: the clip sets differ, not the model.

For each round: clips, reference words per clip, share of reference words in Latin script,
drug mentions per 100 words, and WER (punctuation removed) for the unbiased IndicConformer text
and for the previous Whisper model on the same clips. Then WER per template category pooled over
the three rounds, with each round's category mix. Writes results/v6/round_mix.json.

    uv run python -m integration.asr_round_mix
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path

from integration.pipeline import fs_path, read_json, write_json
from m7_eval.asr_metrics import levenshtein
from m7_eval.textnorm import compare_norm, strip_punct

ROOT = Path(__file__).resolve().parents[1]
ROUNDS = {
    "v4": ("results/v4/vocab/confirmation/greedy", "results/v4/win/confirmation/baseline"),
    "v5": ("results/v5/confirmation/greedy_a", "results/v5/confirmation/baseline"),
    "v6": ("results/v6/v6", "results/v6/baseline"),
}
CATEGORIES = {  # data/templates file names
    "a": "ASHA fever/cough",
    "b": "answers across turns",
    "c": "stopped early",
    "d": "no antibiotic for a cold",
    "e": "pharmacist",
    "f": "nurse symptoms",
    "g": "physician (English-heavy)",
    "h": "follow-up",
    "i": "negation traps",
}
LATIN = re.compile(r"[A-Za-z]")


def words(text: str) -> list[str]:
    return strip_punct(compare_norm(text)).split()


def speech(folder: str) -> list[dict]:
    rows = [read_json(f) for f in fs_path(ROOT / folder).glob("*.json")]
    return [r for r in rows if r["input"]["variant"] != "non_speech"]


def main() -> Path:
    per_round, mix = {}, {}
    by_cat: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for name, (new_dir, old_dir) in ROUNDS.items():
        new, old = speech(new_dir), speech(old_dir)
        ref_words = sum(len(words(r["reference_text"])) for r in new)
        latin = sum(sum(bool(LATIN.search(w)) for w in words(r["reference_text"])) for r in new)
        drugs = sum(r["critical"]["drug"]["reference_mentions"] for r in new)
        new_edits = sum(
            levenshtein(words(r["reference_text"]), words(r["transcript"]["text"])) for r in new
        )
        old_edits = sum(
            levenshtein(words(r["reference_text"]), words(r["transcript"]["text"])) for r in old
        )
        per_round[name] = {
            "speech_clips": len(new),
            "reference_words_per_clip": ref_words / len(new),
            "latin_script_word_share": latin / ref_words,
            "drug_mentions_per_100_words": 100 * drugs / ref_words,
            "wer_nopunct_new_indicconformer": new_edits / ref_words,
            "wer_nopunct_previous_whisper": old_edits / ref_words,
        }
        mix[name] = Counter(r["input"]["conversation"].split("-")[1][0] for r in new)
        for r in new:
            c = r["input"]["conversation"].split("-")[1][0]
            ref = words(r["reference_text"])
            by_cat[c][0] += levenshtein(ref, words(r["transcript"]["text"]))
            by_cat[c][1] += len(ref)
    categories = {
        c: {
            "name": CATEGORIES.get(c, c),
            "wer_nopunct_new_pooled": edits / total,
            "clips": {r: mix[r][c] for r in ROUNDS},
        }
        for c, (edits, total) in sorted(by_cat.items())
    }
    out = ROOT / "results/v6/round_mix.json"
    write_json(
        {
            "note": "WER here removes punctuation, so it is lower than the primary WER in "
            "RESULTS.md files; the comparison between rounds is the same.",
            "rounds": per_round,
            "categories": categories,
        },
        out,
    )
    return out


if __name__ == "__main__":
    print(main())
