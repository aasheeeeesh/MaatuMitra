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


def part_of(single, other):
    """True when `single` is one named component of the combination `other`."""
    return single != other and single in other.split("-")


PREFIX_MIN, PREFIX_MARGIN = 80, 10  # fixed on 10 Dec 2026 before the 160-recording rerun


def prefix_rival(f, words, pack):
    """A shortened name (ಅಮಾಕ್ಸಿ) followed by a word that completes a combination (ಕ್ಯಾ ~ ಕ್ಲಾವ್)."""
    from medicine_context import sound_key
    from rapidfuzz.fuzz import ratio

    heard, end = f.get("name_heard"), f.get("name_end")
    if not heard or end is None or " " in heard or not words:
        return None
    later = [w for w in words if w.get("start") is not None and w["start"] >= end - 0.0051]
    if not later:
        return None
    nxt = later[0]
    joined = sound_key(heard + nxt["text"])
    local = {d["id"]: [n for n in d["names"] if not n.isascii()] for d in pack["drugs"]}
    single = [n for n in local.get(f["name"], []) if sound_key(n) != sound_key(heard)]
    for drug, names in local.items():
        if not part_of(f["name"], drug):
            continue
        if not any(sound_key(n).startswith(sound_key(heard)) for n in names):
            continue  # the heard form is not a shortened start of this combination
        combo = max((ratio(joined, sound_key(n)) for n in names), default=0)
        alone = max((ratio(joined, sound_key(n)) for n in single), default=0)
        if combo >= PREFIX_MIN and combo - alone >= PREFIX_MARGIN:
            return dict(
                drug=drug,
                heard=f"{heard} {nxt['text']}",
                source="shortened_name",
                audio_start=f["name_start"],
                audio_end=nxt.get("end") or end,
            )
    return None


def compound_conflicts(out, candidates, words=None, pack=None):
    """Hold back a single-drug field when a combination containing it was heard on the same words.

    Example: the rules read "ಅಮಾಕ್ಸಿ" as amoxicillin while the acoustic decoder heard
    "ಅಮಾಕ್ಸಿ ಕ್ಯಾ" as amoxicillin-clavulanate. Neither name is prefilled; the worker chooses.
    Returns the conflicts so the caller can attach them to the visible suggestion.
    """
    kept, conflicts = [], []
    for f in out["fields"]:
        start, end = f.get("name_start"), f.get("name_end")
        rivals = []
        if (
            f["type"] == "medicine"
            and not f.get("origin")
            and start is not None
            and end is not None
        ):
            rivals = [
                c
                for c in candidates
                if part_of(f["name"], c["drug"])
                and c["audio_start"] < end + 0.3
                and start < c["audio_end"] + 0.3
            ]
        if not rivals and pack and f["type"] == "medicine" and not f.get("origin"):
            rival = prefix_rival(f, words, pack)
            rivals = [rival] if rival else []
        if rivals:
            conflicts.append((f, rivals[0]))
        else:
            kept.append(f)
    out["fields"] = kept
    return conflicts


def attach_conflicts(suggestions, conflicts):
    for f, rival in conflicts:
        hint = {k: f.get(k) for k in ("status", "dose", "days")}
        target = next((s for s in suggestions if s["drug"] == rival["drug"]), None)
        if target is None:
            target = dict(rival)
            suggestions.insert(0, target)
        suggestions[:] = [s for s in suggestions if s["drug"] != f["name"]]
        target["alternatives"] = [rival["drug"], f["name"]]
        target["rule_reading"] = {"drug": f["name"], "heard": f.get("name_heard"), **hint}
        target["audio_start"] = min(target["audio_start"], f["name_start"])
        target["audio_end"] = max(target["audio_end"], f["name_end"])
    return suggestions
