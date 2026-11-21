# Round v7 results: FAILED 5/7 — the deployed v6 text stays in the app

21 November 2026. Protocol: `PROTOCOL.md` (committed before any output, plus amendment 1 during
selection). Code: `integration/asr_v7_data.py`, `integration/kn_lm.py`, `integration/asr_v7.py`.

## 1. A data defect was found and fixed (applies to all models)

The gold text writes doses as digits ("500 mg", "೫೦೦"). The text-to-speech input kept those
digits; MMS-TTS turns ASCII digits into a short garbled sound and drops Kannada digits, so the
audio never said the number. In the v4-v6 clips, **0 of 30** digit mentions were recognised by
any model, and none could have been. v7 audio speaks the digits as Kannada number words (TTS
input only; gold unchanged; table not native-validated). Results on v7 audio are therefore not
comparable with earlier rounds.

## 2. Selection (80 already-used DEV conversations, 160 clips + 2 controls)

Punctuation-free WER (lower is better); all on the same v7 audio.

| Configuration | WER | Eligible (guards) |
|---|---|---|
| v6 text (deployed) | 36.5% | reference |
| greedy + repair | 36.1% | yes |
| greedy + repair + written form | 33.8% | yes |
| beam + repair | 35.8% | yes |
| **beam + repair + written form** | **33.5%** | yes — **frozen** |
| Wikipedia LM, 5 settings, with written form | 29.9-34.4% | **no**: negation hits fell (54 → 48-50) and negation extras rose (13 → 18-20) |

The Wikipedia language model recovered more drug names (22 → 29-34) but pulled ಮಾತ್ರೆ ("tablet")
to the common word ಮಾತ್ರ ("only"), split words, and changed negation spellings, so the
pre-registered guards excluded it.

## 3. Confirmation (40 DEV conversations never given to any recognizer, 80 clips + 2 controls)

| Measure | Previous (Whisper) | Deployed v6 text | v7 frozen (beam + repair + written form) |
|---|---|---|---|
| CER | 46.2% | 23.2% | **21.4%** |
| WER (primary, with punctuation) | 91.9% | **51.9%** | 52.4% |
| WER, punctuation removed | 78.0% | 39.3% | 38.6% |
| Drug names in text | 0 / 86 | 3 / 86 | 3 / 86 |
| Numbers found / extra | 98 / 10 | 101 / 9 | **107** / 11 |
| Units found / extra | 32 / 1 | 24 / 5 | **36 / 0** |
| Negation found / extra | 24 / 20 | 27 / 18 | 28 / 17 |
| Medication rows missing / false | 82 / 0 | 79 / 0 | 79 / 0 |
| Record fields matching gold | 27 | 31 | 32 |

Paired per-conversation differences (n = 40, bootstrap 10,000, seed 20261121):

- WER (no punctuation), v7 − v6: **−0.4 points, 95% CI [−2.5, +1.8]**: not shown.
- WER without the written-form step, v7 − v6: +0.7 points, CI [−1.1, +2.7].
- CER, v7 − v6: **−1.6 points, CI [−2.7, −0.6]**: better.
- WER, v7 − previous Whisper: −40.7 points, CI [−53.3, −28.8].
- Drug suggestions: 30 of 83 missed drug names correctly suggested (coverage 0.36), 30 of 32
  suggestions correct (precision 0.94); none on the controls.

| Criterion | Result |
|---|---|
| 1 paired WER CI below zero | **fail** |
| 2 same without written form | **fail** |
| 3 CER not worse | pass |
| 4 numbers, units, negation not worse | pass |
| 5 no more drug extras or false rows | pass |
| 6 controls empty, no suggestions | pass |
| 7 suggestion coverage ≥ 0.30, precision ≥ 0.75 | pass |

## 4. Interpretation

- The selection WER gain (36.5% → 33.5%) did **not** hold on new conversations. Most of it came
  from the written-form step, which matched the selection set's spelling conventions; on the
  confirmation set the gain was within noise, and the primary WER with punctuation was 0.5
  points worse. Beam search without a language model gave no real WER gain.
- Real, smaller gains held: character error −1.6 points (CI excludes zero), units 24 → 36 with
  no extra units, numbers 101 → 107. These were not enough to meet the pre-registered rule, so
  **the app keeps the v6 text**.
- A general-Wikipedia language model is the wrong domain for spoken clinic Kannada: it trades
  negation accuracy for fluency. A safe language model would need domain text that this project
  does not have legitimately (the gold and templates must not be used).
- This was the fourth round on the same question; the confirmation set is now used.
