# Round v7 protocol: better transcript text from the same acoustic model

Written 2026-11-21, committed before any v7 recognizer output existed.

## Question

Can the deployed v6 transcript text (IndicConformer greedy + Fix A, unbiased) be made more
accurate, measured by word error and the critical terms, **without** writing any drug name the
recognizer did not produce and without making numbers, units or negation worse?

## Data (results/v7/data_plan.json, committed earlier)

- New audio for the same MMS-TTS voice in which digit doses are **spoken** (see
  `integration/asr_v7_data.py`: in v4-v6 audio, digits were garbled or silent, so 0 of 30 digit
  mentions could be recognised by any model). Gold text is unchanged. Clean and white-noise
  SNR 10 dB copies of each conversation, plus the silence and noise controls.
- **Selection:** the 80 DEV conversations already used in v4-v6 (160 clips). Tuning allowed.
- **Confirmation:** 40 DEV conversations never given to any recognizer (80 clips), drawn with
  seed 20261121, spread over the template categories. Used once, after freezing.
- Because the audio changed, every comparison is made on the same v7 audio, on this machine:
  deployed v6 text vs the frozen v7 configuration vs the previous Whisper model. Numbers are
  **not** comparable with earlier rounds.

## Changes tested (integration/asr_v7.py)

- **R** orthographic repair: generic script rules only (a vowel sign may follow only a consonant,
  once; no doubled virama). No word lists.
- **LM** CTC beam search (ctc-beam-decoder 0.2.0, beam 128) fused with a Kannada Wikipedia
  trigram (integration/kn_lm.py). No project text in the LM: not templates, gold or lexicon.
  Grid: (alpha, beta) in (0.3, 1.0), (0.5, 1.5), (0.8, 2.0), (1.0, 3.0).
- **W** written form: Kannada number words directly before a dose unit become digits; six
  English loanwords that the notes write in Latin (mg, ml, tablet, injection, fever, ok) are
  written in Latin; "ಎಂಜಿ"/"ಎಂಎಲ್" are split into letters as the notes write them. Chosen from the
  gold convention of the **selection** conversations only. Drug names are never rewritten.
- Drug suggestions keep the v6 rule (biased decode compared with the text; never written in).

## Selection rule (fixed now)

Among configurations whose selection totals, compared with v6 text on the same clips, have
drug extras and false medication rows not higher, number, unit and negation hits not lower,
negation extras at most 1 higher, and empty controls: freeze the one with the lowest
punctuation-free WER; ties go to the simpler configuration (greedy before LM, smaller alpha).

## Confirmation criteria (frozen configuration F vs deployed v6 text, 40 new conversations)

1. Paired per-conversation punctuation-free WER difference (F − v6; unit: conversation, mean
   of clean and noisy; bootstrap 10,000, seed 20261121): 95% interval entirely below zero.
2. The same, for F **without the written-form step**: interval entirely below zero (so the gain
   is not formatting alone). If F has no W step, criterion 2 equals criterion 1.
3. Paired per-conversation CER: upper end of the 95% interval below +0.01 (not worse).
4. Number hits and unit hits not lower than v6; negation hits not lower and negation extras at
   most 1 higher.
5. Drug extras and false medication rows not higher than v6.
6. Both controls give empty text and no suggestions.
7. Suggestions: coverage ≥ 0.30 and precision ≥ 0.75 (the v6 thresholds).

All seven must pass to replace v6 in the app. Results are reported whatever the outcome,
including the primary WER with punctuation and the comparison with the previous Whisper model.
This is the fourth round on the same question, which raises the chance of a lucky pass.

## Amendment 1 (2026-11-21, selection phase; no confirmation output had been inspected)

On the selection clips, LM fusion at alpha 0.3 / beta 1.0 recovered more drug names
(22 → 34) but split words ("ತೆಗೆದು ಕೊಳ್ಳಿ") and pulled ಮಾತ್ರೆ ("tablet") to the common word
ಮಾತ್ರ ("only"), lowering negation hits (54 → 50) and raising negation extras (13 → 18).
Stronger settings (alpha 0.5-1.0, beta 1.5-3.0) were therefore not completed. Added to the
selection grid: beam search without an LM (beam 128, no hotwords), and weaker LM settings
with little or no insertion bonus: (0.2, 0.0), (0.3, 0.0), (0.5, 0.5). The selection rule and
the seven confirmation criteria are unchanged. The previous Whisper model was already being run
on the confirmation clips (its outputs are not inspected before freezing).
