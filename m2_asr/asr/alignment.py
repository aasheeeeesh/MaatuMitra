"""Conservative mapping of model word times to the stored transcript's exact offsets.

No timing/confidence is fabricated for unmatched letters. Model probabilities are
uncalibrated proxies, not the probability a clinical statement is correct.
"""

from __future__ import annotations

import math
import unicodedata

from .base import clean_text


def align_words(transcript: dict, model_words: list[dict]) -> dict:
    text, cursor, mapped = transcript["text"], 0, []
    duration = transcript.get("audio_duration_s")
    for word in model_words:
        surface = clean_text(word.get("word", ""))
        start, end, probability = word.get("start"), word.get("end"), word.get("probability")
        if not surface or not isinstance(start, int | float) or not isinstance(end, int | float):
            continue
        if not math.isfinite(start) or not math.isfinite(end) or end < start or start < 0:
            continue
        at = text.find(surface, cursor)
        if at < 0:
            continue
        cursor = at + len(surface)
        if duration is not None:
            start, end = min(start, duration), min(end, duration)
        confidence = (
            float(probability)
            if isinstance(probability, int | float)
            and math.isfinite(probability)
            and 0 <= probability <= 1
            else None
        )
        mapped.append((at, cursor, float(start), float(end), confidence))
    for token in transcript["words"]:
        a, b = token["char_start"], token["char_end"]
        matches = [m for m in mapped if m[0] < b and a < m[1]]
        # Splitting/merging in the recogniser is allowed only when every stored
        # letter/mark/digit is covered. Punctuation is not required for timing.
        covered = {i for m in matches for i in range(max(a, m[0]), min(b, m[1]))}
        required = {i for i in range(a, b) if unicodedata.category(text[i])[0] in "LMN"}
        if not matches or not required <= covered:
            continue
        token["start"] = min(m[2] for m in matches)
        token["end"] = max(m[3] for m in matches)
        probs = [m[4] for m in matches]
        token["conf"] = min(probs) if all(p is not None for p in probs) else None
    return transcript
