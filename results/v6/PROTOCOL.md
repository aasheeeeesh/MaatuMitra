# Round v6 — "suggest, don't replace" (pre-registered)

Written and committed **before** the v6 plan or any v6 output exists (2026-11-16, parent
commit `e2549b5`). This is the **third** round on drug-name recognition (v4, v5 failed; see
their `RESULTS.md`). Reports must say three rounds were run.

## The design being tested

v4 and v5 showed that writing vocabulary-biased text into the transcript turns garbled drug
names into clean-looking **wrong** drugs (cephalexin for cefuroxime, zinc for diclofenac). v6
keeps the transcript and the record unbiased and uses the biased decode only as reviewer
suggestions:

- **Transcript and record:** IndicConformer greedy decoding + Fix A (v5's `greedy_a`). The
  record is extracted from this text only.
- **Suggestions:** the v5 frozen decode (CTC beam, width 128, V34 drug list, weight 20, Fix A)
  on the same model output is aligned word-by-word with the plain text (`difflib`, no autojunk).
  Wherever the biased decode has a drug-list name that the aligned plain words do not, the
  reviewer is shown an **unconfirmed suggestion** ("possible: <drug> — check the audio") linked
  to the plain-text span. Suggestions are never written into the transcript or the record.
  Code: `integration/drug_suggestions.py` (committed with this protocol).

No setting is tuned in v6: every decoder setting is fixed from v5 and the alignment rule is fixed
here, so there is no selection phase.

## How the thresholds were chosen (disclosed)

The suggestion method was tried on the **already-used** v4 and v5 outputs (development data)
before this protocol: coverage of missed drug mentions 0.41–0.56, precision 0.88–1.00 across the
four used sets; the wrong suggestions were zinc (3) and cephalexin (1). The thresholds below are
set below those observed values. The 26 reserve conversations were not looked at.

## Data

The **26 reserve conversations** listed in `results/v5/plan.json` (`reserve_conversations`),
never used for any decoding decision; earlier exposure is the same as described in the v5
protocol. Each contributes `clean` and `white_snr10` clips (all present and matching their
indexed SHA-256; on-demand clips were rebuilt and verified before v5) = **52 speech clips**, plus
the 2 non-speech controls. Plan written once to `results/v6/plan.json` with every audio and
reference SHA-256. Run once, on this PC (Windows 11 x86, CPU), paired with the current app model.

## Measures

For the v6 text (`greedy_a`) and the current app model (`whisper-small-vaani-kannada`, beam 3,
unchanged): corpus CER/WER; exact drug/number/unit/negation hits and extras; missing and false
medication rows against `data/gold_v2`; control outputs; paired per-conversation CER (bootstrap,
seed 20261118, 1000 resamples).

For suggestions, per clip (multiset comparison, positions not checked — an approximation):
drug mentions **missed** by the v6 text; suggestions that name a missed drug (**correct**);
all other suggestions (**wrong**). Coverage = correct / missed; precision = correct / all
suggestions; Wilson 95% intervals reported.

## Criteria (all must hold to put this design into the app)

1. Text accuracy: paired per-conversation CER difference (v6 text − current) has a 95% interval
   entirely below 0.
2. Numbers and negation: v6 text hits ≥ current hits, for each.
3. No invented drugs in the record: v6 text drug extras ≤ current + 1, and false medication
   rows ≤ current + 1.
4. Controls: empty text and no suggestions for both controls.
5. Suggestion coverage ≥ **0.30** of drug mentions missed by the v6 text.
6. Suggestion precision ≥ **0.75**.

If all hold, the app may switch to the v6 text with suggestions shown as unconfirmed items to the
reviewer (a separate, tested integration step). Every wrong suggestion found here will be listed.
If any fails, the app keeps its current recognizer.

## Limits stated in advance

Third round (more chances of a lucky pass). One synthetic voice, DEV-only, 52 clips; references
not native-validated. Unbiased text alone does not recover medication rows; the benefit depends on
a reviewer accepting correct suggestions after listening, which is **not** measured here. The new
recognizer gives no word timings (the current one does), which affects per-field audio playback.
