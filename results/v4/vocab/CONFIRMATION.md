# Confirmation round — pre-registered criteria (one-time use)

Written and committed **before any confirmation clip is decoded** (2026-11-16, parent commit
`192f047`). Confirmed unused before writing: no `confirmation/` outputs existed for any
configuration on this PC; the Mac handoff also reports the phase as never started.
The selection results (`results/v4/vocab/summary.json`) were known when these criteria were
written; the confirmation outputs were not.

## Population

`results/v4/asr_reliability/plan.json` (sha256 `e83ec0fd…ddeeec`), phase **confirmation**:
18 DEV conversations, two per category a–i, disjoint from the 9 selection conversations,
each clean and white_snr10 = **36 speech clips**, plus the 2 non-speech controls. One
synthetic TTS voice; DEV only; references not native-validated. Decoded once, on this PC
(Windows 11 x86, CPU), so both systems are paired on the same machine and inputs.

## Systems compared

- **Current app model (baseline):** `whisper-small-vaani-kannada` CT2 int8, beam 3, word
  timestamps, non-speech guard — `integration.asr_reliability --config baseline`, written to
  `results/v4/win/confirmation/baseline`.
- **Frozen candidate:** `results/v4/vocab/frozen.json` (sha256 `3dc85133…22bb07c6`) —
  IndicConformer int8 + CTC beam search (width 128) biased toward the fixed 34-drug list at
  weight 20, written to `results/v4/vocab/confirmation/v34_w20`. No setting may change.
- **Secondary, not decisive:** IndicConformer greedy from the same model outputs
  (`results/v4/vocab/confirmation/greedy`), reported only to separate the effect of the
  vocabulary from the effect of the acoustic model.

## Measures

As in the selection round: corpus CER/WER; exact drug/number/unit/negation hits and invented
words ("extras"); missing and false medication rows against `data/gold_v2`; control outputs.
CER difference is also tested per conversation (clean/noisy average) with the existing paired
bootstrap (`m7_eval.stats.paired_bootstrap`, seed 20261116, 1000 resamples).

## Deployment criteria (all must hold to replace the app's recognizer)

1. **Medication rows:** candidate missing medication rows ≤ 0.8 × baseline missing rows.
2. **No new invention problem:** candidate false medication rows ≤ baseline false rows + 1,
   **and** candidate invented drug words ≤ 2 across the 36 clips.
3. **Drug names:** candidate drug hits > baseline drug hits.
4. **Text accuracy:** the paired per-conversation CER difference (candidate − baseline) has a
   95% interval entirely below 0.
5. **Numbers and negation:** candidate hits ≥ baseline hits for each.
6. **Controls:** both controls give empty output for the candidate.

If all six hold, the candidate may be integrated into the main app, still with mandatory human
review, and every invented-drug case found here must be listed in the report. If any fails, the
app keeps its current recognizer and the failure is reported as the result.

## Limits stated in advance

36 clips from 18 conversations is small; one synthetic voice cannot show real-speaker
behaviour; exact-match scoring is a lower bound; the 0.8 and "+1" thresholds are judgement
calls set before seeing outputs. Passing does not establish clinical reliability.
