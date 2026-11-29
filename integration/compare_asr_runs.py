"""Compare two runs of the same frozen ASR plan (e.g. the Mac outputs vs a re-run on other
hardware): per config, how many transcripts are byte-identical and how far the rest differ.

    uv run python -m integration.compare_asr_runs results/v4/asr_reliability results/v4/win
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from m7_eval.asr_metrics import levenshtein

ROOT = Path(__file__).resolve().parents[1]


def _long(path: Path) -> Path:
    # Windows: deep checkouts can exceed MAX_PATH; the \?\ prefix lifts the limit.
    if path.drive and not str(path).startswith(chr(92) * 2):
        return Path(chr(92) * 2 + "?" + chr(92) + str(path.resolve()))
    return path


def load(folder: Path, phase: str, config: str) -> dict:
    files = (_long(folder) / phase / config).glob("*.json")
    return {p.name: json.loads(p.read_text(encoding="utf-8")) for p in files}


def compare(a_dir: Path, b_dir: Path, phase: str = "selection") -> list[dict]:
    rows = []
    for config in sorted(p.name for p in (_long(b_dir) / phase).iterdir() if p.is_dir()):
        a, b = load(a_dir, phase, config), load(b_dir, phase, config)
        common = sorted(a.keys() & b.keys())
        if not common:
            continue
        differing = {
            n: levenshtein(list(a[n]["transcript"]["text"]), list(b[n]["transcript"]["text"]))
            for n in common
            if a[n]["transcript"]["text"] != b[n]["transcript"]["text"]
        }
        ref = sum(b[n]["metrics"]["ref_chars"] for n in common)
        rows.append(
            {
                "config": config,
                "files": len(common),
                "identical": len(common) - len(differing),
                "char_differences": sum(differing.values()),
                "cer_a": sum(a[n]["metrics"]["char_edits"] for n in common) / ref,
                "cer_b": sum(b[n]["metrics"]["char_edits"] for n in common) / ref,
                "differing_files": differing,
            }
        )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    parser.add_argument("--phase", default="selection")
    args = parser.parse_args()
    rows = compare(ROOT / args.a, ROOT / args.b, args.phase)
    for r in rows:
        print(
            f"{r['config']:12} identical {r['identical']}/{r['files']}  "
            f"char differences {r['char_differences']}  CER {r['cer_a']:.4f} vs {r['cer_b']:.4f}"
        )
