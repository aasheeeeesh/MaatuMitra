"""POST-HOC check (not a pre-registered metric): how many negation misses are only the
spelling variant ಇಲ್ಲಾ (colloquial long final vowel) written as ಇಲ್ಲ, the same word "no".

The primary exact-match negation counts are unchanged; this only explains them. Run after
round v8:  uv run python -m integration.negation_variants   (-> results/v8/negation_variants.json)
"""

from __future__ import annotations

from collections import Counter

from integration.asr_v8 import OUT, ROOT
from integration.pipeline import fs_path, read_json, write_json
from m7_eval.asr_metrics import load_terms

VARIANTS = {"ಇಲ್ಲಾ": "ಇಲ್ಲ"}
SYSTEMS = ("whisper_baseline", "v6_text", "protected_lm_a05_b05_RW")


def _fold(c: Counter) -> Counter:
    out: Counter = Counter()
    for k, v in c.items():
        out[VARIANTS.get(k, k)] += v
    return out


def main():
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    report = {}
    for system in SYSTEMS:
        t = Counter()
        for f in fs_path(OUT / "confirmation" / system).glob("*.json"):
            r = read_json(f)
            if r["input"]["variant"] == "non_speech":
                continue
            ref = Counter(terms.extract(r["reference_text"])["negation"])
            hyp = Counter(terms.extract(r["transcript"]["text"])["negation"])
            t["mentions"] += sum(ref.values())
            t["exact_found"] += sum((ref & hyp).values())
            t["exact_extra"] += sum((hyp - ref).values())
            t["variant_aware_found"] += sum((_fold(ref) & _fold(hyp)).values())
            t["variant_aware_extra"] += sum((_fold(hyp) - _fold(ref)).values())
        report[system] = dict(t)
    out = OUT / "negation_variants.json"
    write_json({"note": __doc__.strip().splitlines()[0], "variants": VARIANTS, **report}, out)
    return out


if __name__ == "__main__":
    print(main())
