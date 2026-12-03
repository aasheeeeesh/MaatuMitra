# Round v8 protocol: a language model that may not touch critical words

Written 2026-11-21 after round v7 failed, committed before any v8 output existed. A quick
exploration on the v7 **selection** clips (80 used conversations) motivated it: replacing only
non-critical regions with the language-model words lowered punctuation-free WER from 35.8% to
33.1% (beam text without the written-form step) while every number, unit and negation count
stayed identical by construction, and exact drug names rose from 23 to 34 with no extras.

## Method (integration/asr_v8.py)

- Same acoustic model and v7 audio recipe (digits spoken). Same orthographic repair (R) and
  written form (W) as v7.
- Two decodes of the same log-probabilities: beam 128 without LM ("plain") and beam 128 fused
  with the Kannada Wikipedia trigram (integration/kn_lm.py). Words are aligned (difflib); a
  differing region takes the LM words **unless** either side contains a negation cue, number
  or unit (the m7 critical-term lists), in which case the plain words are kept.
- Grid: (alpha, beta) in (0.5, 0.5), (0.8, 0.5), (0.8, 1.0), each with and without W.
- Drug suggestions keep the v6 rule.

## Data (results/v8/data_plan.json)

- Selection: the 80 v4-v6 conversations plus the 40 v7 confirmation conversations (240 clips),
  tuning allowed.
- Confirmation: 40 DEV conversations never given to any recognizer (seed 20261122, spread over
  template categories), clean + white-noise SNR 10 dB, plus the two controls. Used once.

## Selection rule

Same as v7: among protected configurations passing the v7 guards against v6 text on the
selection clips, the lowest punctuation-free WER; ties to smaller alpha, then without W.

## Confirmation criteria

The seven v7 criteria, unchanged (frozen configuration vs deployed v6 text): (1) paired
punctuation-free WER CI below zero; (2) the same without the written-form step; (3) paired CER
CI upper end below +0.01; (4) numbers, units, negation hits not lower, negation extras at most 1
higher; (5) drug extras and false medication rows not higher; (6) controls empty, no
suggestions; (7) suggestion coverage ≥ 0.30 and precision ≥ 0.75. All seven must pass for the
app to change. Reported whatever the outcome, with the primary WER (punctuation kept), v7's
frozen configuration and the previous Whisper model on the same clips. This is the fifth round
on the question; the risk of a lucky pass is disclosed.
