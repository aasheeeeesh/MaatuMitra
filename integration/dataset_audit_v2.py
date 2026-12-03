"""Post-publication dataset audit; no labels, split membership or frozen hashes are changed."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from contracts.validate import validate_doc
from integration.pipeline import write_json
from m7_eval.frames import load_families, overlap_rows
from m7_eval.guard import SplitGuard
from m7_eval.textnorm import compare_norm

ROOT = Path(__file__).resolve().parents[1]


def main():
    splits = {
        s: set((ROOT / f"data/splits/{s}.txt").read_text(encoding="utf-8").split())
        for s in ("dev", "test")
    }
    rows, invalid = [], []
    texts = {s: {} for s in splits}
    for split, ids in splits.items():
        for cid in sorted(ids):
            path = ROOT / f"data/gold_v2/{cid}.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            errors = validate_doc("gold.v2", doc)
            if errors:
                invalid.append({"id": cid, "errors": errors[:3]})
            text = "\n".join(t["text"] for t in doc["turns"])
            digest = hashlib.sha256(compare_norm(text).encode()).hexdigest()
            texts[split].setdefault(digest, []).append(cid)
            gr = doc["gold_record"]
            rows.append(
                {
                    "id": cid,
                    "split": split,
                    "family": doc["template_family_id"],
                    "encounter_type": gr["encounter_type"],
                    "code_switched": bool(re.search(r"[A-Za-z]", text)),
                    "has_negation": doc["tags"]["has_negation"],
                    "medications": len(gr["medications"]),
                    "symptoms": len(gr["symptoms"]),
                    "source": "synthetic template",
                    "reference_type": "script intent, not independently audio-verified",
                    "native_validated": False,
                    "clinical_validated": False,
                }
            )
    guard = SplitGuard(ROOT, "test")
    families = load_families(
        guard, json.loads((ROOT / "data/splits/split_plan.json").read_text(encoding="utf-8"))
    )
    frames = overlap_rows(families)
    lock_errors, missing_audio = [], 0
    for line in (ROOT / "data/splits/test.lock").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        expected, name = line.split(maxsplit=1)
        path = ROOT / name
        if not path.exists():
            if name.startswith("data/audio/"):
                missing_audio += 1
            else:
                lock_errors.append({"file": name, "error": "missing"})
        elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            lock_errors.append({"file": name, "error": "hash mismatch"})
    common = sorted(set(texts["dev"]) & set(texts["test"]))
    overlap = [{"dev_ids": texts["dev"][key], "test_ids": texts["test"][key]} for key in common]
    family_sets = {s: {r["family"] for r in rows if r["split"] == s} for s in splits}
    summary = {
        "scope": "post-publication audit of already exposed corpus; no fresh held-out claim",
        "n_conversations": len(rows),
        "invalid_gold_v2": invalid,
        "conversation_id_overlap": sorted(splits["dev"] & splits["test"]),
        "template_family_overlap": sorted(family_sets["dev"] & family_sets["test"]),
        "normalised_exact_text_overlap": overlap,
        "test_turn_frames": dict(
            Counter(r["frame_status"] for r in frames if r["split"] == "test")
        ),
        "test_lock_errors": lock_errors,
        "missing_locked_audio": missing_audio,
        "counts": {
            s: {
                "conversations": sum(r["split"] == s for r in rows),
                "families": len(family_sets[s]),
                "with_negation": sum(r["split"] == s and r["has_negation"] for r in rows),
                "code_switched": sum(r["split"] == s and r["code_switched"] for r in rows),
            }
            for s in splits
        },
        "limits": [
            "synthetic references lack native/clinical validation",
            "one TTS speaker; pitch shifts are not independent speakers",
            "family separation does not imply all sentence frames are new",
            "same AI-assisted process authored gold and code",
        ],
    }
    write_json(summary, ROOT / "results/v2/dataset_audit.json")
    write_json({"rows": rows}, ROOT / "results/v2/dataset_inventory.json")
    print(
        json.dumps(
            {
                k: v
                for k, v in summary.items()
                if k not in ("normalised_exact_text_overlap", "invalid_gold_v2")
            }
        )
    )


if __name__ == "__main__":
    main()
