"""Prepare a blinded, offline medicine listening exercise or score a completed review."""

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path

from integration.experiment1 import ROOT, digest

SEED = "maatumitra-listening-20261209/"


def write_table(path, rows):
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def prepare(results, audio_root, dest):
    dest.mkdir(parents=True, exist_ok=False)
    packet = dest / "01-listen-first"
    packet.mkdir()
    second = dest / "02-review-suggestions"
    second.mkdir()
    team = dest / "03-team-only"
    team.mkdir()
    manifest = json.loads((results / "context/manifest.json").read_text())
    by_id = {
        r["id"]: r
        for r in map(json.loads, (results / "context/predictions.jsonl").read_text().splitlines())
    }

    def rank(key):
        return hashlib.sha256((SEED + key).encode()).hexdigest()

    chosen = []
    for family in sorted({e["family"] for e in manifest}):
        group = [e for e in manifest if e["family"] == family]
        cid = min({e["conversation"] for e in group}, key=rank)
        chosen.append([e for e in group if e["conversation"] == cid])
    chosen.sort(key=lambda pair: rank("order/" + pair[0]["conversation"]))
    answer, assisted, key = [], [], []
    for i, pair in enumerate(chosen):
        variant = ["clean", "white_snr10"][i % 2]
        e = next(r for r in pair if r["variant"] == variant)
        name = f"clip-{i + 1:02}"
        wav = audio_root / e["audio_file"]
        assert digest(wav) == e["audio_sha256"]
        shutil.copyfile(wav, packet / (name + ".wav"))
        record = by_id[e["audio_id"]]
        assert record["status"] == "completed"
        answer.append(
            dict(clip=name, certainty="", heard_medicines="", heard_dose_or_negation="", notes="")
        )
        fields = [f["name"] for f in record["fields"] if f["type"] == "medicine"]
        assisted.append(
            dict(
                clip=name,
                direct_medicines="|".join(fields),
                suggested_medicines="|".join(s["drug"] for s in record["arms"]["combined"]),
                certainty="",
                heard_medicines="",
                notes="",
            )
        )
        key.append(
            dict(
                clip=name,
                id=e["audio_id"],
                family=e["family"],
                variant=variant,
                expected="|".join(record["reference"]),
                sha256=e["audio_sha256"],
            )
        )
    write_table(packet / "answers.csv", answer)
    write_table(second / "answers.csv", assisted)
    write_table(team / "key.csv", key)
    shutil.copyfile(ROOT / "data/lexicon/drugs.csv", packet / "fixed-formulary.csv")
    (packet / "Instructions.txt").write_text(
        "Listen to each made-up Kannada visit independently. Use headphones. Enter certainty as clear or unsure. For a clear answer, enter every medicine you hear using generic_en names from the fixed formulary separated by |. Leave that field empty if you heard no medicine. Record doses and negations verbatim if audible. Record uncertainty and unfamiliar names in notes. Save your answers and give the file to your coordinator before opening part 02.\n"
    )
    (second / "Instructions.txt").write_text(
        "After giving the coordinator your independent answers, listen to the same WAVs again. The two columns are the interface's direct fields and its unconfirmed suggestions. You may reject every option or add missing names. Enter your final heard_medicines and clear/unsure using the same rules. Return your file separately. This exercise measures within-person changes after exposure to suggestions. Repetition can also affect answers.\n"
    )


def summarize(keyfile, answersfile):
    def read(path):
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        by_id = {r["clip"]: r for r in rows}
        if not by_id or len(by_id) != len(rows):
            raise ValueError("Missing rows or duplicate clip identifiers")
        return by_id

    key, answers = read(keyfile), read(answersfile)
    if key.keys() != answers.keys():
        raise ValueError("Clip sets differ")
    with (ROOT / "data/lexicon/drugs.csv").open() as f:
        names = {r["generic_en"].strip().casefold() for r in csv.DictReader(f)}
    counts = dict(
        expected_clips=len(key),
        clear=0,
        unsure=0,
        unanswered=0,
        hits=0,
        missing=0,
        extra=0,
        exact_sets=0,
    )
    for i, a in answers.items():
        certainty = a["certainty"].strip().casefold()
        if certainty in ("", "unsure"):
            counts["unsure" if certainty else "unanswered"] += 1
            continue
        if certainty != "clear":
            raise ValueError(f"{i}: enter clear or unsure")
        gold = {x for x in key[i]["expected"].split("|") if x}
        heard = {x.strip().casefold() for x in a["heard_medicines"].split("|") if x.strip()}
        if heard - names:
            raise ValueError(f"{i}: use the fixed formulary or mark unsure: {heard - names}")
        counts["clear"] += 1
        counts["hits"] += len(gold & heard)
        counts["missing"] += len(gold - heard)
        counts["extra"] += len(heard - gold)
        counts["exact_sets"] += int(heard == gold)
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(dest="mode", required=True)
    build = modes.add_parser("prepare")
    for name in ("results", "audio-root", "dest"):
        build.add_argument("--" + name, type=Path, required=True)
    score = modes.add_parser("score")
    score.add_argument("key", type=Path)
    score.add_argument("answers", type=Path)
    args = p.parse_args()
    if args.mode == "prepare":
        prepare(args.results, args.audio_root, args.dest)
    else:
        print(json.dumps(summarize(args.key, args.answers), indent=2))
