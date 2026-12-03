# Drug-vocabulary decoding — results and decision

Synthetic DEV data, one TTS voice, Windows 11 x86 CPU. Not native-validated; no clinical
reliability is established by these numbers. Protocol: `PROTOCOL.md` (selection, committed
`3f9c821`) and `CONFIRMATION.md` (deployment criteria, committed `abd3da1`), both written
before the outputs they govern.

## Decision

**Do not replace the app's recognizer.** The frozen candidate (IndicConformer + CTC beam
search biased toward the fixed 34-drug list, weight 20) passed 4 of the 6 pre-registered
criteria and failed 2. The main demo keeps `whisper-small-vaani-kannada`.

## Confirmation round (36 speech clips from 18 unused DEV conversations + 2 controls)

| | Current app model | Frozen candidate | (Secondary: same model, greedy) |
|---|---|---|---|
| Character error (corpus) | 31.7% | **15.2%** | 15.6% |
| Word error | 75.7% | 44.1% | 44.6% |
| Drug names found | 2 / 40 | **26 / 40** | 4 / 40 |
| Invented drug words | 0 | **2** | 1 |
| Medication rows missing (of gold) | 38 | **14** | 36 |
| False medication rows | 0 | **2** | 1 |
| Numbers found | 73 / 84 | **69 / 84** | 76 / 84 |
| Negation words found | 9 / 20 | 15 / 20 | 15 / 20 |
| Record fields matching gold | 16 | 128 | 24 |
| Controls with output | 0 / 2 | 0 / 2 | 0 / 2 |

Paired per-conversation CER difference (candidate − current, n = 18): −0.168, 95% interval
[−0.234, −0.106].

| Criterion | Result |
|---|---|
| 1. Missing medication rows ≤ 0.8 × current (14 ≤ 30.4) | pass |
| 2. False rows ≤ current + 1 **and** invented drugs ≤ 2 (2 > 1) | **fail** |
| 3. More drug names (26 > 2) | pass |
| 4. Paired CER interval below 0 | pass |
| 5. Numbers and negation not worse (numbers 69 < 73) | **fail** |
| 6. Controls empty | pass |

## What went wrong, concretely

1. **Invented "zinc" (ಜಿಂಕ್).** All three invented drugs across both rounds are "zinc" on a
   white-noise clip, each becoming a false medication row: `m1-g5-012` (selection),
   `m1-b7-003` and `m1-h6-003` (confirmation). The short hotword is pulled out of noise.
2. **Words split at a vowel sign.** On 6 clips the biased decoder output, e.g., "ನ ಾಲ್ಕು" for
   "ನಾಲ್ಕು" (four): a space inserted before a dependent vowel sign, which breaks exact matching.
   Greedy decoding of the same model outputs got these numbers right (76/84). This is a decoder
   artefact, not a recognition loss.

Both look fixable, but **any fix is a new experiment**: the confirmation set is now used and
must not be used to tune. Testing a fix needs a fresh, pre-registered round on DEV
conversations not used in v4.

## Record of an interruption

The first confirmation attempt stopped on a Windows path-length error after writing 3 of 38
entries per system (2 controls + the first clean clip). They were not inspected and no decision
was computed. After an infrastructure-only fix (`e308a06`), the run resumed and kept those 3
entries only after checking that their inputs and settings were identical.

## Selection round, for reference (18 clips)

Greedy: CER 19.9%, drugs 2/20, missing rows 16. Frozen setting: CER 18.9%, drugs 11/20
(+1 invented: zinc), missing rows 9, false rows 1. See `summary.json`.
