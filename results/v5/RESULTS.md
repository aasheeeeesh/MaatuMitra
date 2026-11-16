# Round v5 — results and decision

Second round on this question (v4 was the first). Synthetic DEV data, one TTS voice, Windows 11
x86 CPU; not native-validated; no clinical reliability is established. Protocol:
`PROTOCOL.md` (committed `dec77b9` before the plan or any output existed); plan `8476c28`;
selection and frozen setting `7bf4a65`, before any confirmation decoding.

## Decision

**Do not replace the app's recognizer.** The frozen v5 setting failed the same 2 of 6
pre-registered criteria as v4. The demo keeps `whisper-small-vaani-kannada`.

## Selection (9 new conversations, 18 clips + 2 controls)

No configuration invented a drug on these clips. The rule therefore preferred the most drug
hits and chose **V34 (including zinc) at weight 20 + Fix A** over the V33 (Fix B) variants:
drugs 11/22 vs 1/22 for `greedy_a`; missing medication rows 11 vs 21. Weights 25 and 30 were
ineligible (they lost numbers). Fix B was therefore **not** part of the confirmed setting.

## Confirmation (18 new conversations, 36 clips + 2 controls)

| | Current app model | Frozen v5 setting | (Secondary: greedy + Fix A) |
|---|---|---|---|
| Character error | 33.8% | **22.2%** | 22.0% |
| Word error | 71.2% | 51.5% | 50.7% |
| Drug names found | 2 / 40 | **18 / 40** | 3 / 40 |
| Wrong drug names produced | 0 | **2** | 0 |
| Medication rows missing | 36 | **21** | 35 |
| False medication rows | 0 | **2** | 0 |
| Numbers found | 64 / 84 | **63 / 84** | 65 / 84 |
| Negation words found | 10 / 24 | 11 / 24 | 11 / 24 |
| Record fields matching gold | 25 | 99 | 34 |
| Controls with output | 0 / 2 | 0 / 2 | 0 / 2 |

Paired per-conversation CER difference (candidate − current, n = 18): −0.135, 95% interval
[−0.259, −0.035].

| Criterion | Result |
|---|---|
| 1. Missing rows ≤ 0.8 × current (21 ≤ 28.8) | pass |
| 2. False rows ≤ current + 1 and invented drugs ≤ 2 (2 > 1) | **fail** |
| 3. More drug names (18 > 2) | pass |
| 4. Paired CER interval below 0 | pass |
| 5. Numbers and negation not worse (numbers 63 < 64) | **fail** (by one) |
| 6. Controls empty | pass |

## What the failures are

Both "invented" drugs are **substitutions of a spoken drug by a different drug from the list**,
on white-noise clips, where greedy decoding had garbled the name:

- `m1-c5-006` noisy: **cefuroxime** said → greedy "ಸಕ್ಲಾಕ್ಸಿನ್" → biased **cephalexin** (ಸೆಫಲೆಕ್ಸಿನ್).
- `m1-i4-003` noisy: **diclofenac** said → greedy "ದಿಕ್ಕೋಸನ" → biased **zinc** (ಜಿಂಕ್).

So biasing turns an obviously garbled name, which a reviewer would notice, into a clean-looking
**wrong** drug name, which a reviewer may not. Across v4 and v5, 4 of 72 confirmation clips
(all noisy) produced a wrong drug. Fix B (dropping zinc) would not have prevented the
cephalexin substitution.

Fix A worked as intended: biased decoding lost numbers on 2 clips (one conversation) relative to
greedy, against 6 clips in v4; the remaining shortfall versus the current app model is one
number (63 vs 64).

## What this suggests (not tested)

Text-level biasing is unsafe as a silent replacement. A safer design would keep the recognized
text unbiased and use the vocabulary only to **suggest** a drug for words the plain decoder
garbled, shown to the reviewer as an uncertain match to confirm against the audio. That is a
different system and would need its own pre-registered round on the 26 reserve conversations
(a third round).
