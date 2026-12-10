"""Acoustically anchored alternatives for the review screen."""

from difflib import SequenceMatcher
from functools import cache

if __package__:
    from .extract import norm, pack
else:
    from extract import norm, pack


@cache
def vocabulary():
    """The same whole Kannada drug forms for every visit."""
    return {drug["names"][1]: drug["id"] for drug in pack("kn")["drugs"]}


def aligned_proposals(plain, biased, seconds_per_frame):
    """Require a time-aligned plain reading that resembles the dictionary name."""
    names = vocabulary()
    proposals = []
    for word in biased:
        name = norm(word.text)
        if name not in names or word.start is None or word.end is None:
            continue
        overlap = [
            p
            for p in plain
            if p.start is not None
            and p.end is not None
            and p.start < word.end
            and word.start < p.end
        ]
        if not overlap:
            continue
        heard = " ".join(p.text for p in overlap)
        source = norm(heard).replace(" ", "")
        resemblance = SequenceMatcher(None, source, name, autojunk=False).ratio()
        if name in norm(heard).split() or resemblance < 0.50:
            continue
        proposals.append(
            {
                "drug": names[name],
                "heard": heard,
                "source": "acoustic_vocabulary",
                "audio_start": round(min(word.start, overlap[0].start) * seconds_per_frame, 2),
                "audio_end": round(max(word.end, overlap[-1].end) * seconds_per_frame, 2),
                "status": "unconfirmed",
            }
        )
    return proposals


def combine(out, acoustic):
    """Keep one review candidate per identity per visit. Direct fields take precedence."""
    seen = {f["name"] for f in out["fields"] if f["type"] == "medicine"}
    result = []
    for candidate in [*acoustic, *out["suggestions"]]:
        if candidate["drug"] not in seen:
            result.append(candidate)
            seen.add(candidate["drug"])
    return result


# Vowel length and consonant aspiration commonly vary in borrowed drug names.
# Use this comparison key only to retrieve candidates. Keep the original words as evidence.
_SOUND_GROUPS = (
    "ಅಆ",
    "ಇಈ",
    "ಉಊ",
    "ಎಏ",
    "ಒಓ",
    "ಿೀ",
    "ುೂ",
    "ೆೇ",
    "ೊೋ",
    "ಕಖಗಘ",
    "ಚಛಜಝ",
    "ಟಠಡಢ",
    "ತಥದಧ",
    "ಪಫಬಭ",
    "ಶಷಸ",
    "ಲಳ",
    "ನಣ",
)
_SOUND_TABLE = str.maketrans({letter: group[0] for group in _SOUND_GROUPS for letter in group})


def sound_key(word):
    return norm(word).translate(_SOUND_TABLE).replace("್", "").replace(" ", "")


@cache
def alias_index():
    aliases = []
    for drug in pack("kn")["drugs"]:
        for surface in drug["names"]:
            if any("\u0c80" <= c <= "\u0cff" for c in surface):
                aliases.append((drug["id"], sound_key(surface), norm(surface).replace(" ", "")))
    return aliases


def span_proposals(words):
    """Rank one- to three-word spans against the fixed formulary with a runner-up margin."""
    from rapidfuzz.fuzz import ratio

    aliases = alias_index()
    proposals = []
    for i, first in enumerate(words):
        for length in (1, 2, 3):
            span = words[i : i + length]
            if len(span) < length:
                break
            heard = " ".join(w["text"] for w in span)
            literal = norm(heard).replace(" ", "")
            key = sound_key(heard)
            if len(key) < 5:
                continue
            scores = {}
            for drug, pronunciation, spelling in aliases:
                if abs(len(key) - len(pronunciation)) > max(2, len(pronunciation) // 3):
                    continue
                similarity = 0.6 * ratio(key, pronunciation) + 0.4 * ratio(literal, spelling)
                scores[drug] = max(scores.get(drug, 0), similarity)
            ranked = sorted(scores, key=scores.get, reverse=True)
            if not ranked:
                continue
            best = scores[ranked[0]]
            second = scores[ranked[1]] if len(ranked) > 1 else 0
            if best >= 78 and best - second >= 8:
                proposals.append(
                    (
                        best,
                        i,
                        i + length,
                        {
                            "drug": ranked[0],
                            "heard": heard,
                            "source": "spoken_form",
                            "audio_start": first.get("start"),
                            "audio_end": span[-1].get("end"),
                            "status": "unconfirmed",
                            "word_start": i,
                            "word_end": i + length,
                        },
                    )
                )
    used = set()
    result = []
    for _, start, end, candidate in sorted(proposals, key=lambda p: -p[0]):
        indices = set(range(start, end))
        if not indices & used:
            used.update(indices)
            result.append(candidate)
    return result
