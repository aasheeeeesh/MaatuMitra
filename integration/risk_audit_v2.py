"""DEV word-confidence audit that keeps omitted reference tokens in the denominator.

Exact sequence alignment is a mechanical script comparison, not a semantic or
native-speaker judgement. No test references enter this exploratory analysis.
"""

from __future__ import annotations

import difflib
import json
from collections import Counter

from integration.benchmark_v2 import OUT, ROOT, plan
from integration.pipeline import write_json
from m4_verify.config import default_config
from m4_verify.textnorm import tokens
from m4_verify.tune_c7 import _critical


def observations(asr: dict, reference: str, drug_tokens: set[str]) -> dict:
    ref, hyp = tokens(reference), tokens(asr["text"])
    matched_ref, matched_hyp = set(), set()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
        None, [t.text for t in ref], [t.text for t in hyp], autojunk=False
    ).get_opcodes():
        if tag == "equal":
            matched_ref.update(range(i1, i2))
            matched_hyp.update(range(j1, j2))
    predicted = []
    for index, token in enumerate(hyp):
        if not _critical(token.text, drug_tokens):
            continue
        words = [
            w for w in asr["words"] if w["char_start"] < token.end and token.start < w["char_end"]
        ]
        conf = (
            min(w["conf"] for w in words)
            if words and all(w.get("conf") is not None for w in words)
            else None
        )
        predicted.append({"token": token.text, "conf": conf, "wrong": index not in matched_hyp})
    critical_ref = {i for i, token in enumerate(ref) if _critical(token.text, drug_tokens)}
    return {
        "reference_critical_tokens": len(critical_ref),
        "unmatched_reference_critical_tokens": len(critical_ref - matched_ref),
        "predicted": predicted,
    }


def main():
    from faster_whisper.audio import decode_audio
    from faster_whisper.vad import get_speech_timestamps

    lexicon = default_config().lexicon().entity_tokens()
    summaries = {}
    for config in ("greedy", "beam3", "beam3_glossary", "beam3_vad"):
        counts, predicted = Counter(), []
        for row in plan():
            asr = json.loads((OUT / config / f"{row['audio_id']}.json").read_text(encoding="utf-8"))
            reference = json.loads(
                (ROOT / f"data/transcripts/gold/{row['conv_id']}__gold.json").read_text(
                    encoding="utf-8"
                )
            )["text"]
            observed = observations(asr, reference, lexicon)
            counts.update({k: v for k, v in observed.items() if k != "predicted"})
            predicted.extend(observed["predicted"])
        known = [p for p in predicted if p["conf"] is not None]
        wrong = [p for p in known if p["wrong"]]
        right = [p for p in known if not p["wrong"]]
        grid = []
        for threshold in (0.2, 0.4, 0.6, 0.8, 0.9):
            grid.append(
                {
                    "threshold": threshold,
                    "wrong_predicted_tokens_flagged": sum(p["conf"] < threshold for p in wrong),
                    "wrong_predicted_tokens_with_confidence": len(wrong),
                    "correct_predicted_tokens_flagged": sum(p["conf"] < threshold for p in right),
                    "correct_predicted_tokens_with_confidence": len(right),
                    "reference_omissions_or_substitutions_not_scoreable_by_confidence": counts[
                        "unmatched_reference_critical_tokens"
                    ],
                }
            )
        summaries[config] = {
            **counts,
            "predicted_critical_tokens": len(predicted),
            "predicted_critical_tokens_missing_confidence": len(predicted) - len(known),
            "grid": grid,
        }
    guard_rows = []
    for row in plan():
        path = ROOT / row["file"]
        if not path.exists():
            path = OUT / "audio" / row["variant"] / f"{row['conv_id']}.wav"
        guard_rows.append(
            {
                "id": row["audio_id"],
                "kind": "speech",
                "accepted": bool(
                    get_speech_timestamps(decode_audio(str(path), sampling_rate=16000))
                ),
            }
        )
    for name in ("noise", "silence"):
        guard_rows.append(
            {
                "id": name,
                "kind": "non_speech",
                "accepted": bool(
                    get_speech_timestamps(decode_audio(str(OUT / "audio" / f"control-{name}.wav")))
                ),
            }
        )
    write_json(
        {
            "scope": "Exploratory DEV audit; exact script-token alignment, not clinical truth",
            "word_probability": "uncalibrated model proxy, not probability of clinical correctness",
            "confidence": summaries,
            "reject_only_speech_guard": guard_rows,
            "decision": "Keep 0.6 as an explicitly UNTUNED heuristic. Missing/deleted speech has no usable model confidence; neither this study nor the proxy certifies clinical safety. Use beam3 without trimming, reject wholly undetected speech, and require human audio review.",
        },
        ROOT / "results/v2/risk_audit.json",
    )


if __name__ == "__main__":
    main()
