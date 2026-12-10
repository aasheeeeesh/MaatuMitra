"""Recompute comparison tables from immutable per-recording predictions."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from integration.experiment1 import ROOT, SMOKE_IDS, score
from integration.medicine_eval.benchmark import extract, identities
from m7_eval.asr_metrics import load_terms
from voice_prototype.server.medicine_agreement import confirmed_by_both, normalized_reading


def read_rows(folder):
    with (folder / "predictions.jsonl").open() as f:
        return [json.loads(line) for line in f]


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def ratio(a, b):
    return a / b if b else None


def acoustic_metrics(engine, arm, population, variant, rows):
    done = [r for r in rows if r["status"] == "completed"]
    result = []
    for ref in ("original", "tts"):
        metrics = [r["scores"][ref] for r in done]

        def pooled(k, d, metrics=metrics):
            return ratio(sum(m[k] for m in metrics), sum(m[d] for m in metrics))

        row = dict(
            engine=engine,
            arm=arm,
            population=population,
            variant=variant,
            reference=ref,
            expected=len(rows),
            completed=len(done),
            failed=len(rows) - len(done),
            wer=pooled("word_edits", "ref_words"),
            cer=pooled("char_edits", "ref_chars"),
            wer_no_punct=pooled("word_edits_nopunct", "ref_words_nopunct"),
            mean_wer=np.mean([m["wer"] for m in metrics]) if metrics else None,
            mean_cer=np.mean([m["cer"] for m in metrics]) if metrics else None,
            latency_median_s=np.median([r["seconds"] for r in done]) if done else None,
            latency_p95_s=np.quantile([r["seconds"] for r in done], 0.95) if done else None,
            real_time_factor=ratio(
                sum(r["seconds"] for r in done), sum(r["duration_s"] for r in done)
            ),
        )
        for cat in ("drug", "number", "unit", "negation"):
            for k in ("hits", "extra", "missing", "reference_mentions", "exact"):
                row[f"{cat}_{k}"] = sum(m["terms"][cat][k] for m in metrics)
            row[f"{cat}_exact_recording_rate"] = ratio(row[f"{cat}_exact"], len(metrics))
            hit = row[f"{cat}_hits"]
            row[f"{cat}_precision"] = ratio(hit, hit + row[f"{cat}_extra"])
            row[f"{cat}_recall"] = ratio(hit, row[f"{cat}_reference_mentions"])
        for cat in ("dose", "unit"):
            for k in ("hits", "supported"):
                row[f"{cat}_literal_{k}"] = sum(
                    r["scores"]["annotated_fields"][cat][k] for r in done
                )
        result.append(row)
    return result


def paired_text(name, before, after):
    """Score pooled changes over complete conversation pairs in each reference condition."""
    by_arm = [{r["id"]: r for r in arm if r["status"] == "completed"} for arm in (before, after)]
    keys = sorted(by_arm[0].keys() & by_arm[1].keys())
    groups = {}
    for key in keys:
        groups.setdefault(key.split("__")[0], []).append(key)
    pairs = [group for group in groups.values() if len(group) == 2]
    if not pairs:
        return []
    rng = np.random.default_rng(20261209)
    idx = rng.integers(len(pairs), size=(10000, len(pairs)))
    results = []
    for ref in ("original", "tts"):
        for metric, edits, denom in (
            ("wer", "word_edits", "ref_words"),
            ("cer", "char_edits", "ref_chars"),
        ):
            counts = []
            for group in pairs:
                diff, total = 0, 0
                for key in group:
                    a, b = (arm[key]["scores"][ref] for arm in by_arm)
                    assert a[denom] == b[denom]
                    total += a[denom]
                    diff += b[edits] - a[edits]
                counts.append([diff, total])
            values = np.array(counts)
            samples = values[idx].sum(axis=1)
            lower, upper = np.quantile(samples[:, 0] / samples[:, 1], [0.025, 0.975])
            results.append(
                dict(
                    comparison=name,
                    metric=metric,
                    reference=ref,
                    conversations=len(pairs),
                    delta=values[:, 0].sum() / values[:, 1].sum(),
                    lower95=lower,
                    upper95=upper,
                )
            )
    return results


def score_visits(rows):
    for r in rows:
        direct = {f["name"] for f in r["fields"] if f["type"] == "medicine"}
        votes = confirmed_by_both(r["raw"]["medicine_candidates"])
        r["counts"]["agreement_only"] = identities(set(r["reference"]), direct, votes)
    summary = []
    for variant in ("all", "clean", "white_snr10"):
        group = [r for r in rows if variant == "all" or r["variant"] == variant]
        for arm in group[0]["counts"]:
            totals = {
                key: sum(r["counts"][arm][key] for r in group) for key in group[0]["counts"][arm]
            }
            hits = totals["direct"] + totals["recovered"]
            precision = ratio(hits, hits + totals["false_direct"] + totals["false_suggestions"])
            recall = ratio(hits, totals["reference"])
            summary.append(
                dict(
                    variant=variant,
                    arm=arm,
                    n=len(group),
                    **totals,
                    review_reach=recall,
                    review_set_precision=precision,
                    review_set_f1=ratio(2 * precision * recall, precision + recall)
                    if precision
                    else None,
                    suggestion_precision=ratio(
                        totals["recovered"], totals["recovered"] + totals["false_suggestions"]
                    ),
                )
            )
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    out = args.out
    context = read_rows(out / "context")
    assert len(context) == 160 and len({r["id"] for r in context}) == 160
    successful = [r for r in context if r["status"] == "completed"]
    summary = score_visits(successful)
    write_csv(out / "medicine-review.csv", summary)
    rng = np.random.default_rng(20261209)
    grouped = {}
    for r in successful:
        grouped.setdefault(r["cid"], []).append(r["counts"])
    pairs = [v for v in grouped.values() if len(v) == 2]
    totals = np.array(
        [
            [
                sum(t["combined"]["recovered"] - t["current"]["recovered"] for t in p),
                sum(t["current"]["reference"] for t in p),
            ]
            for p in pairs
        ]
    )
    resamples = totals[rng.integers(len(pairs), size=(10000, len(pairs)))].sum(axis=1)
    deltas = resamples[:, 0] / resamples[:, 1]
    (out / "paired-reach.json").write_text(
        json.dumps(
            dict(
                n_conversations=len(pairs),
                draws=10000,
                difference=totals[:, 0].sum() / totals[:, 1].sum(),
                ci95=list(np.quantile(deltas, [0.025, 0.975])),
            ),
            indent=2,
        )
    )
    asr = []
    entries = {e["audio_id"]: e for e in json.loads((out / "context/manifest.json").read_text())}
    sample = set(json.loads((out / "turbo/configuration.json").read_text())["sample_ids"])
    sample_keys = {k for k, e in entries.items() if e["conversation"] in sample}
    smoke_ids = {r["id"] for r in context if r["cid"] in SMOKE_IDS}
    terms = load_terms(ROOT, ROOT / "m7_eval/configs/critical_terms.yaml")
    alternatives = []
    readings = []
    for r in successful:
        raw = r["raw"]
        reading = normalized_reading(
            raw["words"],
            raw["medicine_candidates"],
            extract.pack("kn"),
            extract.norm,
            extract._is_negation,
        )
        alternative = dict(r, scores=score(entries[r["id"]], reading, terms))
        alternatives.append(alternative)
        readings.append(
            dict(
                id=r["id"],
                raw=raw["text"],
                suggested_reading=reading,
                changed=reading != raw["text"],
            )
        )
    write_csv(out / "alternative-readings.csv", readings)
    arms = [("Voice", "raw", context), ("Voice", "review_reading", alternatives)]
    controls = []
    coverage = []
    for key in ["silence", "noise"]:
        result = json.loads((out / "context" / (key + ".json")).read_text())
        controls.append(
            dict(
                engine="Voice",
                arm="combined",
                id=key,
                status="completed",
                text=result["text"],
                error="",
            )
        )

    for engine in ("qwen", "qwen-forced", "whisper-large", "turbo", "noise"):
        rs = read_rows(out / engine)
        for arm in sorted({r.get("arm", "unbiased") for r in rs}):
            arm_rows = [r for r in rs if r.get("arm", "unbiased") == arm]
            expected = (
                (sample_keys | smoke_ids | {"silence", "white-noise"})
                if engine == "turbo"
                else set(sample_keys)
                if engine == "noise"
                else smoke_ids | {"silence", "white-noise"}
            )
            if engine.startswith("qwen"):
                expected.add("french-runtime-control")
            observed = {r["id"] for r in arm_rows}
            assert len(arm_rows) == len(observed) and not observed - expected
            coverage.append(
                dict(
                    engine=engine,
                    arm=arm,
                    expected=len(expected),
                    completed=sum(r["status"] == "completed" for r in arm_rows),
                    failed=sum(r["status"] != "completed" for r in arm_rows),
                    missing=len(expected - observed),
                    missing_ids=" ".join(sorted(expected - observed)),
                )
            )
            for r in arm_rows:
                if not r["id"].startswith("m1-"):
                    controls.append(
                        dict(
                            engine=engine,
                            arm=arm,
                            id=r["id"],
                            status=r["status"],
                            text=r.get("text", ""),
                            error=r.get("error", ""),
                        )
                    )
            arms.append(
                (
                    engine,
                    arm,
                    [
                        r
                        for r in rs
                        if r.get("arm", "unbiased") == arm and r["id"].startswith("m1-")
                    ],
                )
            )
    coverage.append(
        dict(
            engine="Voice",
            arm="combined",
            expected=len(entries),
            completed=len(successful),
            failed=len(context) - len(successful),
            missing=len(set(entries) - {r["id"] for r in context}),
            missing_ids="",
        )
    )
    write_csv(out / "coverage.csv", coverage)
    write_csv(out / "controls.csv", controls)
    common = smoke_ids.intersection(
        *[
            {r["id"] for r in rs if r["status"] == "completed"}
            for engine, _, rs in arms
            if engine != "noise"
        ]
    )
    for engine, arm, rs in arms:
        populations = {
            "smoke": [r for r in rs if r["id"] in smoke_ids],
            "common_smoke": [r for r in rs if r["id"] in common],
        }
        if engine == "Voice":
            populations["all_dev"] = rs
        if engine in {"Voice", "turbo", "noise"}:
            populations["family_sample"] = [r for r in rs if r["id"] in sample_keys]
        if engine == "noise":
            populations = {"family_sample": populations["family_sample"]}
        for population, records in populations.items():
            for var in ("all", "clean", "white_snr10"):
                subset = [r for r in records if var == "all" or r["id"].endswith("__" + var)]
                if subset:
                    asr.extend(acoustic_metrics(engine, arm, population, var, subset))
    arm_data = {(engine, arm): rs for engine, arm, rs in arms}
    paired = []
    for name, before, after in [
        ("Voice review reading minus raw", ("Voice", "raw"), ("Voice", "review_reading")),
        ("Turbo with formulary minus Turbo without", ("turbo", "unbiased"), ("turbo", "formulary")),
        ("Turbo without formulary minus Voice raw", ("Voice", "raw"), ("turbo", "unbiased")),
        ("Filtered minus untreated Voice", ("noise", "combined"), ("noise", "denoised_combined")),
    ]:
        base, candidate = arm_data[before], arm_data[after]
        if before[0] == "turbo" or after[0] == "turbo":
            base = [r for r in base if r["id"] in sample_keys]
            candidate = [r for r in candidate if r["id"] in sample_keys]
        paired.extend(paired_text(name, base, candidate))
    write_csv(out / "paired-asr.csv", paired)
    # Replayed display readings have no independent inference or latency measurement.
    for row in asr:
        if row["arm"] == "review_reading":
            for metric in ("latency_median_s", "latency_p95_s", "real_time_factor"):
                row[metric] = None
    write_csv(out / "asr-metrics.csv", asr)
    noise_rows = [r for r in read_rows(out / "noise") if r["status"] == "completed"]
    write_csv(
        out / "noise-review.csv",
        [
            dict(
                arm=arm,
                variant=variant,
                **{
                    k: sum(
                        r["counts"][k]
                        for r in noise_rows
                        if r["arm"] == arm and r["variant"] == variant
                    )
                    for k in noise_rows[0]["counts"]
                },
            )
            for arm in sorted({r["arm"] for r in noise_rows})
            for variant in ("clean", "white_snr10")
        ],
    )

    details = []
    for r in successful:
        for k, c in r["counts"].items():
            details.append(dict(id=r["id"], arm=k, **c))
    per_drug = []
    for medicine in extract.pack("kn")["drugs"]:
        name = medicine["id"]
        for arm in ("current", "combined"):
            n = hits = extra = 0
            for r in successful:
                present = name in r["reference"]
                surfaced = any(
                    f["type"] == "medicine" and f["name"] == name for f in r["fields"]
                ) or any(c["drug"] == name for c in r["arms"][arm])
                n += int(present)
                hits += int(present and surfaced)
                extra += int(surfaced and not present)
            per_drug.append(
                dict(medicine=name, arm=arm, expected=n, correct=hits, extra=extra, missed=n - hits)
            )
    write_csv(out / "per-drug.csv", per_drug)
    write_csv(out / "per-recording-medicine.csv", details)
    failures = [
        {"engine": e, "arm": a, "id": r["id"], "error": r.get("error", "")}
        for e, a, rs in arms
        for r in rs
        if r["status"] != "completed"
    ]
    (out / "failed-recordings.json").write_text(json.dumps(failures, indent=2))
    print("Scored", len(successful), "voice clips and", len(common), "common smoke recordings")


if __name__ == "__main__":
    main()
