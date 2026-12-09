"""Turn a transcript into record fields using a language pack (rules, never free generation).

Every field keeps the words it came from and their lowest recognizer confidence. A drug is
recorded only on an exact match with the pack; a near match becomes an UNCONFIRMED
suggestion that never enters the record. Negations, numbers and units are taken only from
what was heard.
"""

from __future__ import annotations

import difflib
import json
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import regex

PACKS = Path(__file__).parent / "packs"
LANGS = ("kn", "hi", "ta")
WINDOW = 8  # words after a drug or symptom in which its dose, days or "not" may appear
SUGGEST_RATIO = 0.75
LOW_CONFIDENCE = 0.6
PUNCT = regex.compile(r"[\p{P}\p{S}]+")


@dataclass
class Tok:
    text: str
    confidence: float = 1.0
    start: float | None = None  # seconds into the recording, when the recognizer knows
    end: float | None = None


def _span(toks: list[Tok]) -> tuple[float | None, float | None]:
    starts = [t.start for t in toks if t.start is not None]
    ends = [t.end for t in toks if t.end is not None]
    return (min(starts) if starts else None, max(ends) if ends else None)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).replace("‌", "").replace("‍", "")
    return PUNCT.sub(" ", s).casefold().strip()


@cache
def pack(lang: str) -> dict:
    if lang not in LANGS:
        raise ValueError(f"Unsupported language {lang!r}")
    return json.loads((PACKS / f"{lang}.json").read_text("utf-8"))


def tokens_from(words: list[dict] | None, text: str) -> list[Tok]:
    """Recognizer words (with confidence) if given, else the text split into words."""
    if words:
        out = []
        for w in words:
            out += [
                Tok(t, float(w.get("confidence", 1.0)), w.get("start"), w.get("end"))
                for t in norm(w["text"]).split()
            ]
        return out
    return [Tok(t) for t in norm(text).split()]


# ------------------------------------------------------------------ written form
def written_form(toks: list[Tok], p: dict) -> list[Tok]:
    """English loanwords in Latin, letter units split, number words before a dose unit as
    digits (the round-v7 'W' step, generalised to any language pack)."""
    mapped: list[Tok] = []
    for t in toks:
        for part in p["loanwords"].get(t.text, t.text).split():
            mapped.append(Tok(part, t.confidence, t.start, t.end))
    numbers = {tuple(k.split()): v for k, v in p["number_words"].items()}
    longest = max(map(len, numbers), default=1)
    out, i = [], 0
    while i < len(mapped):
        for n in range(min(longest, len(mapped) - i), 0, -1):
            key = tuple(t.text for t in mapped[i : i + n])
            nxt = mapped[i + n].text if i + n < len(mapped) else None
            if key in numbers and nxt in p["dose_units"]:
                conf = min(t.confidence for t in mapped[i : i + n])
                out.append(Tok(numbers[key], conf, *_span(mapped[i : i + n])))
                i += n
                break
        else:
            out.append(mapped[i])
            i += 1
    return out


# ------------------------------------------------------------------ matching helpers
def _names(items: list[dict]) -> list[tuple[str, tuple[str, ...]]]:
    pairs = [(it["id"], tuple(norm(n).split())) for it in items for n in it["names"]]
    return sorted((p for p in pairs if p[1]), key=lambda p: -len(p[1]))


def _is_negation(word: str, p: dict) -> bool:
    if word in p["not_negation"]:
        return False
    return word in p["negation_words"] or any(regex.search(s, word) for s in p["negation_suffixes"])


def _number(word: str, p: dict) -> str | None:
    if regex.fullmatch(r"\d+(\.\d+)?", word):
        return word
    return p["number_words"].get(word)


def _unit(seq: list[str], p: dict) -> tuple[str, int] | None:
    for unit, forms in p["units"].items():
        for form in sorted(forms, key=lambda f: -len(f.split())):
            parts = norm(form).split()
            if seq[: len(parts)] == parts:
                return unit, len(parts)
    return None


# ------------------------------------------------------------------ extraction
def extract(text: str, lang: str, words: list[dict] | None = None) -> dict:
    p = pack(lang)
    toks = written_form(tokens_from(words, text), p)
    texts = [t.text for t in toks]
    drugs, symptoms = _names(p["drugs"]), _names(p["symptoms"])
    antibiotic = {d["id"]: d["antibiotic"] for d in p["drugs"]}
    doses = {d["id"]: d.get("dose_mg") for d in p["drugs"]}
    mentions, i, used = [], 0, set()
    while i < len(texts):
        hit = next(
            ((k, "medicine", len(s)) for k, s in drugs if tuple(texts[i : i + len(s)]) == s), None
        )
        hit = hit or next(
            ((k, "symptom", len(s)) for k, s in symptoms if tuple(texts[i : i + len(s)]) == s), None
        )
        if hit:
            mentions.append((i, i + hit[2], hit[0], hit[1]))
            used.update(range(i, i + hit[2]))
            i += hit[2]
        else:
            i += 1
    fields = []
    for n, (start, end, key, kind) in enumerate(mentions):
        stop = min(end + WINDOW, mentions[n + 1][0] if n + 1 < len(mentions) else len(texts))
        window = texts[end:stop]
        negated = any(_is_negation(w, p) for w in window)
        dose = days = None
        for j, w in enumerate(window):
            value = _number(w, p)
            if value is None:
                continue
            unit = _unit(window[j + 1 :], p)
            if unit and dose is None and kind == "medicine":
                dose = f"{value} {unit[0]}"
            elif j + 1 < len(window) and window[j + 1] in p["days_words"] and days is None:
                days = value
        evidence = toks[start:stop]
        conf = min((t.confidence for t in evidence), default=1.0)
        warning = dose_warning(dose, doses.get(key)) if kind == "medicine" else None
        audio_start, audio_end = _span(evidence)
        name_start, name_end = _span(toks[start:end])
        status = (
            ("not_taken" if negated else "taken")
            if kind == "medicine"
            else ("absent" if negated else "present")
        )
        fields.append(
            {
                "id": f"f{n + 1}",
                "type": kind,
                "name": key,
                "antibiotic": antibiotic.get(key, False),
                "status": status,
                "dose": dose,
                "days": days,
                "evidence": " ".join(t.text for t in evidence),
                "confidence": round(conf, 3),
                "critical": kind == "medicine" or negated,
                "check": "needs_check" if conf < LOW_CONFIDENCE or warning else "unconfirmed",
                "dose_warning": warning,
                "audio_start": audio_start,
                "audio_end": audio_end,
                "name_start": name_start,
                "name_end": name_end,
                "name_heard": " ".join(texts[start:end]),
            }
        )
    return {
        "text": " ".join(texts),
        "fields": merge(fields),
        "suggestions": suggestions(toks, used, p),
        "low_confidence_words": [t.text for t in toks if t.confidence < LOW_CONFIDENCE],
    }


def dose_warning(dose: str | None, ref: dict | None) -> str | None:
    """A reason to re-check a heard dose against the drug's usual adult dose, or None.
    Reference values come from the lexicon (partly unverified); this only asks for a check."""
    if not dose or not ref or not dose.endswith(" mg"):
        return None
    mg = float(dose.split()[0])
    if ref.get("max_daily") and mg > ref["max_daily"]:
        return f"above the usual maximum of {ref['max_daily']:g} mg a day"
    if ref.get("range"):
        lo, hi = ref["range"]
        if not lo <= mg <= hi:
            return f"outside the usual adult dose of {lo:g}–{hi:g} mg"
    elif ref.get("strengths") and mg > 2 * max(ref["strengths"]):
        return f"much higher than the usual {max(ref['strengths']):g} mg strength"
    return None


def merge(fields: list[dict]) -> list[dict]:
    """One card per drug or symptom. A question and its answer often mention it twice; the
    later mention wins, and a conflict ("not" once, "yes" once) is marked for checking."""
    out: dict[tuple, dict] = {}
    for f in fields:
        key = (f["type"], f["name"])
        if key not in out:
            out[key] = dict(f)
            continue
        m = out[key]
        if m["status"] != f["status"]:
            m["check"], m["conflict"] = "needs_check", True
        m["status"] = f["status"]
        m["dose"], m["days"] = f["dose"] or m["dose"], f["days"] or m["days"]
        m["dose_warning"] = f["dose_warning"] or m["dose_warning"]
        if m["audio_start"] is None or (f["audio_start"] or 1e9) < m["audio_start"]:
            m["audio_start"] = (
                f["audio_start"] if f["audio_start"] is not None else m["audio_start"]
            )
        if f["audio_end"] is not None and (
            m["audio_end"] is None or f["audio_end"] > m["audio_end"]
        ):
            m["audio_end"] = f["audio_end"]
        m["evidence"] += " … " + f["evidence"]
        m["confidence"] = min(m["confidence"], f["confidence"])
        m["critical"] = m["critical"] or f["critical"] or m.get("conflict", False)
        if f["check"] == "needs_check":
            m["check"] = "needs_check"
    merged = list(out.values())
    for n, f in enumerate(merged, 1):
        f["id"] = f"f{n}"
    return merged


def suggestions(toks: list[Tok], used: set[int], p: dict) -> list[dict]:
    """Near matches to single-word drug names, shown as UNCONFIRMED; never become fields."""
    single = {n: d["id"] for d in p["drugs"] for n in map(norm, d["names"]) if " " not in n}
    out, seen = [], set()
    for i, t in enumerate(toks):
        if i in used or len(t.text) < 5 or regex.fullmatch(r"\d+", t.text):
            continue
        close = difflib.get_close_matches(t.text, single, n=1, cutoff=SUGGEST_RATIO)
        if close and single[close[0]] not in seen:
            seen.add(single[close[0]])
            out.append(
                {
                    "heard": t.text,
                    "audio_start": t.start,
                    "audio_end": t.end,
                    "drug": single[close[0]],
                    "status": "unconfirmed suggestion: listen and confirm by hand",
                }
            )
    return out


EN_WORDS = {"taken": "given or taken", "not_taken": "NOT taken", "present": "present",
            "absent": "NOT present", "days": "days"}  # fmt: skip


def local_name(field: dict, lang: str) -> str:
    """The drug or symptom name in the language's own script, if the pack has one."""
    items = pack(lang)["drugs" if field["type"] == "medicine" else "symptoms"]
    names = next((it["names"] for it in items if it["id"] == field["name"]), [])
    return next((n for n in names if not regex.search(r"[A-Za-z]", n)), field["name"])


def item_sentence(field: dict, lang: str) -> str:
    """The read-back phrase for one field, in the pack's language (or 'en')."""
    w = EN_WORDS if lang == "en" else pack(lang)["words"]
    parts = [field["name"] if lang == "en" else local_name(field, lang)]
    if field["dose"]:
        parts.append(field["dose"])
    if field["days"]:
        parts.append(f"{field['days']} {w['days']}")
    if field["status"] == "mentioned":
        return " ".join(parts)  # Names alone carry no taking or prescribing status.
    parts.append(w[field["status"]])
    return " ".join(parts)


def yes_no(text: str, lang: str) -> str:
    """'yes', 'no' or 'unclear' for a short spoken answer. Short answers are often clipped by
    the recognizer ("ಹೌದು" heard as "ಹವು", "ಹಾಂ" as "ಹಾ"), so a word also counts when it starts
    like a yes/no word from the language pack. Both or neither -> 'unclear' (ask again)."""
    p = pack(lang)
    words = norm(text).split()
    yes_words, no_words = set(map(norm, p["yes"])), set(map(norm, p["no"]))
    yes_pre, no_pre = tuple(p.get("yes_prefixes", [])), tuple(p.get("no_prefixes", []))
    no_in = p.get("no_contains", [])
    yes = any(w in yes_words or (yes_pre and w.startswith(yes_pre)) for w in words)
    no = any(
        w in no_words or (no_pre and w.startswith(no_pre)) or any(c in w for c in no_in)
        for w in words
    )
    return "yes" if yes and not no else "no" if no and not yes else "unclear"


def match_patient(text: str, patients: list[dict], lang: str) -> dict | None:
    heard = norm(text)
    best, score = None, 0.0
    for pt in patients:
        for name in (pt["names"].get(lang, ""), pt["names"]["en"]):
            for candidate in [heard, *heard.split()]:
                r = difflib.SequenceMatcher(None, candidate, norm(name)).ratio()
                if r > score:
                    best, score = pt, r
    return best if score >= 0.7 else None
