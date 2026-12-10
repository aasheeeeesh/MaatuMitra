"""Plot the measured accuracy and error counts from the paired DEV comparisons."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def load(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def main(out):
    rows = {r["arm"]: r for r in load(out / "medicine-review.csv") if r["variant"] == "all"}
    arms = ["direct", "current", "span", "acoustic", "combined"]
    labels = [
        "Direct fields",
        "Previous review",
        "Spelling + previous",
        "Acoustic + previous",
        "Combined review",
    ]
    fig, ax = plt.subplots(figsize=(8.2, 3.5), layout="constrained")
    y = list(range(len(arms)))
    hits = [int(rows[a]["direct"]) + int(rows[a]["recovered"]) for a in arms]
    false = [int(rows[a]["false_direct"]) + int(rows[a]["false_suggestions"]) for a in arms]
    ax.barh(y, hits, color="#167565", label="Correct identities")
    ax.barh(y, false, left=hits, color="#b55b30", label="Wrong identities")
    for i, (hit, fp) in enumerate(zip(hits, false, strict=True)):
        ax.text(hit + fp + 2, i, f"{hit} correct · {fp} wrong", va="center", fontsize=9)
    ax.set(
        yticks=y,
        yticklabels=labels,
        xlabel="Identities presented across 160 recordings (200 expected)",
        xlim=(0, 200),
        title="Which medicine identities reached the reviewer?",
    )
    ax.invert_yaxis()
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "medicine-recovery.png", dpi=180)
    plt.close(fig)
    metrics = load(out / "asr-metrics.csv")
    arms = [
        ("Voice", "raw"),
        ("Voice", "review_reading"),
        ("turbo", "unbiased"),
        ("turbo", "formulary"),
    ]
    labels = ["IndicConformer", "Suggested reading", "Whisper Turbo", "Turbo + formulary"]
    fig, ax = plt.subplots(figsize=(8.2, 3.5), layout="constrained")
    for i, variant in enumerate(["clean", "white_snr10"]):
        data = [
            next(
                r
                for r in metrics
                if (r["engine"], r["arm"]) == arm
                and r["variant"] == variant
                and r["reference"] == "original"
                and r["population"] == "family_sample"
            )
            for arm in arms
        ]
        bars = ax.bar(
            [j + (0.18 if i else -0.18) for j in range(4)],
            [100 * float(r["wer"]) for r in data],
            width=0.34,
            color=["#167565", "#7794bb"][i],
            label=["Clean", "10 dB white noise"][i],
        )
        ax.bar_label(bars, fmt="%.0f%%", fontsize=8, padding=2)
    ax.set(
        xticks=list(range(4)),
        xticklabels=labels,
        ylabel="Pooled word error rate (%)",
        title="Same 12 conversations, two recordings per conversation",
        ylim=(0, 184),
    )
    ax.legend(frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "models-on-matched-audio.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    main(p.parse_args().out)
