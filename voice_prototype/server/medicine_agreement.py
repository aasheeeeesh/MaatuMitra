"""Anchor proposed medicine names to agreement on the same recognized words."""


def confirmed_by_both(proposals):
    agreements = []
    acoustic = [p for p in proposals if p.get("source") == "acoustic_vocabulary"]
    spelling = [p for p in proposals if p.get("source") == "spoken_form"]
    for form in spelling:
        for candidate in acoustic:
            if candidate["drug"] != form["drug"]:
                continue
            if any(
                p.get(key) is None
                for p in (candidate, form)
                for key in ("audio_start", "audio_end")
            ):
                continue
            start = max(candidate["audio_start"], form["audio_start"])
            end = min(candidate["audio_end"], form["audio_end"])
            if end > start:
                agreements.append({**form, "source": "acoustic_and_spoken_form"})
                break
    return agreements


def supported_spans(words, candidates, pack, norm, is_negation):
    """Yield agreements that can be traced to complete unprotected words."""
    written = [w["text"] for w in words]
    forms = {norm(n) for d in pack["drugs"] for n in d["names"]}
    units = {norm(n) for aliases in pack["units"].values() for n in aliases}
    protected = units | set(pack["number_words"]) | forms
    for c in confirmed_by_both(candidates):
        indices = [
            i
            for i, w in enumerate(words)
            if w.get("start") is not None
            and w.get("end") is not None
            and w["start"] >= c["audio_start"] - 0.0051
            and w["end"] <= c["audio_end"] + 0.0051
        ]
        if not indices:
            continue
        pieces = written[indices[0] : indices[-1] + 1]
        if " ".join(pieces) != c["heard"]:
            continue
        if any(
            norm(w) in protected or is_negation(norm(w), pack) or any(ch.isdigit() for ch in w)
            for w in pieces
        ):
            continue
        yield c, indices


def normalized_reading(words, candidates, pack, norm, is_negation):
    written = [w["text"] for w in words]
    names = {d["id"]: d["names"][1] for d in pack["drugs"]}
    for c, indices in supported_spans(words, candidates, pack, norm, is_negation):
        if " ".join(written[indices[0] : indices[-1] + 1]) != c["heard"]:
            continue
        written[indices[0]] = names[c["drug"]]
        for i in indices[1:]:
            written[i] = ""
    return " ".join(w for w in written if w)


def prefill_names(out, words, candidates, pack, norm, is_negation):
    """Promote a unique anchored identity to an editable draft field once per visit."""
    drugs = {d["id"]: d for d in pack["drugs"]}
    present = {f["name"] for f in out["fields"] if f["type"] == "medicine"}
    for c, _ in supported_spans(words, candidates, pack, norm, is_negation):
        name = c["drug"]
        if name in present or name not in drugs:
            continue
        if any(
            other["drug"] != name
            and other.get("audio_start") is not None
            and other.get("audio_end") is not None
            and other["audio_start"] < c["audio_end"]
            and c["audio_start"] < other["audio_end"]
            for other in candidates
        ):
            continue
        add_prefill(out, c, drugs[name], "matched_audio_and_spelling")
        present.add(name)


def add_prefill(out, c, drug, origin):
    name = c["drug"]
    out["fields"].append(
        dict(
            id="prefill-" + name,
            type="medicine",
            name=name,
            antibiotic=drug["antibiotic"],
            status="mentioned",
            dose=None,
            days=None,
            evidence=c["heard"],
            audio_start=c["audio_start"],
            audio_end=c["audio_end"],
            critical=True,
            check="needs_check",
            origin=origin,
        )
    )
