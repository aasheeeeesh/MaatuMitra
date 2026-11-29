# Round v8 results: PASSED 7/7 — protected language model replaces the v6 text

21 November 2026. Protocol: `PROTOCOL.md` (committed before any v8 output). Code:
`integration/asr_v8.py` (+ `asr_v7.py`, `asr_v7_data.py`, `kn_lm.py`).

## What v8 does

Same IndicConformer acoustic model as v6. The text is beam search (no LM), except that regions
where a Kannada-Wikipedia-trigram-fused decode differs take the LM words, **unless** either
version of the region contains a negation cue, number or unit; those keep the acoustic words.
Then script repair and the written form (doses as digits before a unit; mg, ml, tablet,
injection, fever, ok in Latin). Drug names are never rewritten; drug suggestions keep the v6
rule. The LM uses no project text.

## Selection (120 used conversations, 240 clips): frozen `protected_lm_a05_b05_RW`

Punctuation-free WER: v6 text 37.4% → frozen 32.0% (34.4% without the written-form step).
All three LM settings passed the guards; alpha 0.5 / beta 0.5 had the lowest WER.

## Confirmation (40 DEV conversations never given to any recognizer, 80 clips + 2 controls)

| Measure | Previous (Whisper) | Deployed v6 text | **v8** |
|---|---|---|---|
| WER, primary (punctuation kept) | 94.2% | 48.1% | **42.7%** |
| WER, punctuation removed | 80.2% | 35.0% | **28.7%** |
| CER | 44.4% | 20.1% | **18.2%** |
| Drug names in text | 0 / 82 | 2 / 82 | 3 / 82 |
| Numbers found / extra | 121 / 17 | 125 / 15 | **134 / 9** |
| Units found / extra | 33 / 3 | 26 / 6 | **39 / 0** |
| Negation found / extra | 29 / 19 | 31 / 19 | 31 / 19 |
| Medication rows missing / false | 80 / 0 | 78 / 0 | 77 / 0 |
| Record fields matching gold | 25 | 40 | **52** |
| Drug suggestions correct / made | — | 39 / 40 | 38 / 39 |

Paired per-conversation differences (n = 40, bootstrap 10,000, seed 20261122):

| Comparison | Mean | 95% CI |
|---|---|---|
| WER (no punct.), v8 − v6 | −7.0 points | [−10.1, −4.2] |
| WER (no punct.), v8 without written form − v6 | −4.6 points | [−7.4, −2.2] |
| WER (primary), v8 − v6 | −6.2 points | [−9.1, −3.5] |
| CER, v8 − v6 | −1.7 points | [−3.7, +0.05] |
| WER (no punct.), v8 − previous Whisper | −54.9 points | [−67.3, −43.0] |

Suggestion coverage 38/79 = 0.48 (Wilson 0.37-0.59); precision 38/39 = 0.97 (0.87-1.00).

| Criterion | Result |
|---|---|
| 1 paired WER CI below zero | pass |
| 2 same without written form | pass |
| 3 CER not worse (CI upper end < +1 point) | pass (the CER gain itself is not shown) |
| 4 numbers, units, negation not worse | pass |
| 5 no more drug extras or false rows | pass |
| 6 controls empty, no suggestions | pass |
| 7 suggestion coverage ≥ 0.30, precision ≥ 0.75 | pass |

## Post-hoc: most negation "misses" are a spelling variant (not pre-registered)

`integration/negation_variants.py` → `negation_variants.json`. The gold text often writes "no"
as the colloquial ಇಲ್ಲಾ; the recognizers write ಇಲ್ಲ, the same word. Counting the two as one
(primary exact-match numbers above are unchanged):

| System | Negation found (exact) | Found, ಇಲ್ಲಾ = ಇಲ್ಲ | Extra (exact) | Extra, ಇಲ್ಲಾ = ಇಲ್ಲ |
|---|---|---|---|---|
| Previous (Whisper) | 29 / 64 | 37 / 64 | 19 | 11 |
| v6 text | 31 / 64 | 44 / 64 | 19 | 6 |
| v8 | 31 / 64 | 44 / 64 | 19 | 6 |

So about 13 of v8's 33 missed negations, and 13 of its 19 "extra" ones, are this variant. The
remaining 20 misses (for example ಬೇಡ "don't", ಕೂಡದು "must not") are real recognition errors.
This was examined after the confirmation and is reported as an explanation, not as a result.

## Limits

- About a third of the WER gain is the written-form step (formatting to the notes' convention);
  the rest (−4.6 points) is recognition. Both are reported separately above.
- Without the written form, CER is slightly worse than v6 (20.6% vs 20.1%): the LM fixes whole
  words but sometimes swaps a near-correct spelling for another word.
- Negation is unchanged by design, so this does not fix negation errors; drug names in the text
  barely moved on new conversations (2 → 3), unlike on selection.
- Fifth round on the same question (v4-v8); synthetic single-voice TTS audio; the digit-audio
  fix means numbers are not comparable with v4-v6.
