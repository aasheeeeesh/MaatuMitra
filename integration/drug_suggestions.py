"""Drug-name suggestions that never change the recognized text ("suggest, don't replace").

The record is extracted from the plain (unbiased) transcript. A second decode biased toward the
drug list is aligned word-by-word with it; wherever the biased decode has a drug name and the
plain text at that place has none, a suggestion is produced for the reviewer:
"possible: <drug> — check the audio". Suggestions are separate data; nothing here edits the
transcript or the record.
"""

from __future__ import annotations

import difflib
from collections import Counter


def suggest(plain_text: str, biased_text: str, terms) -> list[dict]:
    """Suggestions for drug names present in `biased_text` but not at the aligned place in
    `plain_text`. Each carries the plain-text span it refers to (code-point offsets; an empty
    span marks an insertion point) so a reviewer can find it in the unchanged transcript."""
    plain, biased = plain_text.split(), biased_text.split()
    starts, pos = [], 0
    for word in plain:
        pos = plain_text.index(word, pos)
        starts.append(pos)
        pos += len(word)
    matcher = difflib.SequenceMatcher(None, plain, biased, autojunk=False)
    out = []
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            continue
        p_seg, b_seg = " ".join(plain[i1:i2]), " ".join(biased[j1:j2])
        new = Counter(terms.extract(b_seg)["drug"]) - Counter(terms.extract(p_seg)["drug"])
        if i1 < i2:
            start, end = starts[i1], starts[i2 - 1] + len(plain[i2 - 1])
        else:
            start = end = starts[i1] if i1 < len(plain) else len(plain_text)
        for drug, count in sorted(new.items()):
            out.extend(
                {
                    "drug": drug,
                    "status": "unconfirmed suggestion; check the audio",
                    "plain_span": {"start": start, "end": end, "text": plain_text[start:end]},
                    "biased_text": b_seg,
                }
                for _ in range(count)
            )
    return out


def score(reference: str, plain_text: str, suggestions: list[dict], terms) -> dict:
    """Per clip: drug mentions missed by the plain text, and how many suggestions name a drug
    that was said but missed (correct) versus anything else (wrong). Multiset comparison per
    clip — positions are not checked, so this is an approximation stated in the protocol."""
    said = Counter(terms.extract(reference)["drug"])
    in_text = Counter(terms.extract(plain_text)["drug"])
    missed = said - in_text
    suggested = Counter(s["drug"] for s in suggestions)
    correct = sum(min(n, missed[d]) for d, n in suggested.items())
    return {
        "missed_mentions": sum(missed.values()),
        "suggestions": sum(suggested.values()),
        "correct": correct,
        "wrong": sum(suggested.values()) - correct,
        "wrong_drugs": sorted((suggested - missed).elements()),
    }


def extra_suggestions(text, existing, recognized):
    """Add new drug identities with a quote from the untouched source transcript."""
    import re

    from voice_prototype.server.medicine_context import span_proposals

    matches = list(re.finditer(r"\S+", text))
    words = [{"text": m.group()} for m in matches]
    seen = {s["drug"] for s in existing} | set(recognized)
    extra = []
    for s in span_proposals(words):
        if s["drug"] in seen:
            continue
        start = matches[s["word_start"]].start()
        end = matches[s["word_end"] - 1].end()
        extra.append(
            {
                "drug": s["drug"],
                "status": "unconfirmed suggestion; check the audio",
                "source": "spoken_form",
                "plain_span": {"start": start, "end": end, "text": text[start:end]},
            }
        )
        seen.add(s["drug"])
    return existing + extra
