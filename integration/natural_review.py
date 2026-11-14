"""Post-hoc field-routing analysis on saved frozen outputs; no inference/tuning."""

import json
import os
from pathlib import Path

from integration.pipeline import write_json
from m4_verify.evaluate import _touches
from m4_verify.verifier import verify
from m7_eval.guard import SplitGuard, require_test_access
from m7_eval.report import git_hash
from m7_eval.scoring import score_record
from m7_eval.stats import wilson

ROOT = Path(__file__).resolve().parents[1]


def main():
    require_test_access(ROOT, os.environ, git_hash(ROOT))
    guard = SplitGuard(ROOT, "test")
    errors = []
    n_fields = 0
    for cid in sorted(guard.ids):
        gold = guard.read_json(f"data/gold_v2/{cid}.json")
        rec = guard.read_json(f"results/m3_extract/test/rules/rules-{cid}.json")
        transcript = guard.read_json(f"data/transcripts/gold/{cid}__gold.json")
        verdict = verify(
            rec,
            transcript,
            encounter_index={transcript["audio_id"]: gold["gold_record"]["patient_ref"]},
        )
        write_json(verdict, ROOT / f"results/integration/test_natural_verdicts/{cid}.json")
        scored = score_record(rec, gold)
        n_fields += len(scored)
        for result in scored:
            if result.severity != "critical":
                continue
            paths = []
            if result.kind == "medication":
                paths = [
                    f"/medications/{i}/{result.field}"
                    for i, med in enumerate(rec["medications"])
                    if med["drug"] == result.item
                ]
            elif result.kind == "record":
                paths = ["/" + result.field]
            flags = [
                c
                for c in verdict["checks"]
                if c["status"] == "flag" and any(_touches(c["field_path"], p) for p in paths)
            ]
            errors.append(
                {
                    "conversation_id": cid,
                    "code": result.code,
                    "field": result.field,
                    "paths": paths,
                    "routed_to_review": bool(flags),
                    "check_ids": sorted({c["check_id"] for c in flags}),
                }
            )
    caught = sum(e["routed_to_review"] for e in errors)
    lo, hi = wilson(caught, len(errors))
    escape_lo, escape_hi = wilson(len(errors) - caught, n_fields)
    summary = {
        "label": "post-hoc saved-output analysis; no model/rule/threshold changed",
        "critical_errors": len(errors),
        "fields_routed_to_review": caught,
        "n_fields": n_fields,
        "critical_fields_not_routed": len(errors) - caught,
        "escaped_wilson95_per_1000": [1000 * escape_lo, 1000 * escape_hi],
        "wilson95": [lo, hi],
        "unmapped_errors": sum(not e["paths"] for e in errors),
        "note": "Field-routing counts broad/cannot-verify flags; it does not prove a specific error was detected. Gold-text extraction, not the full ASR pipeline.",
        "errors": errors,
    }
    write_json(summary, ROOT / "results/integration/test_natural_review.json")
    print(json.dumps({k: v for k, v in summary.items() if k != "errors"}))


if __name__ == "__main__":
    main()
