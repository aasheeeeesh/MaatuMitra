# Round v6 — "suggest, don't replace": results

Third round on drug-name recognition (v4 and v5 failed). Synthetic DEV data, one TTS voice,
Windows 11 x86 CPU; not native-validated; no clinical reliability is established. Protocol
`PROTOCOL.md` (`37cc326`) and plan/runner (`c3ff391`) were committed before any v6 output. The
evaluation was run once on the 26 reserve conversations (52 clips + 2 controls).

## Outcome

**All six pre-registered criteria pass**, so the design may be integrated into the app as a
separate, tested step. Precision passed **exactly at its threshold** (30/40 = 0.75).

| | Current app model | v6 text (unbiased) |
|---|---|---|
| Character error | 47.3% | **23.2%** |
| Word error | 87.6% | 51.4% |
| Drug names in the text | 3 / 86 | 7 / 86 |
| Invented drugs in the text / false medication rows | 0 / 0 | **0 / 0** |
| Numbers found | 127 / 188 | **152 / 188** |
| Negation words found | 9 / 18 | 11 / 18 |
| Medication rows missing | 79 | 75 |
| Record fields matching gold | 34 | 46 |
| Controls with output | 0 / 2 | 0 / 2 |

Paired per-conversation CER difference (v6 − current, n = 26): −0.282, 95% interval
[−0.375, −0.193].

**Suggestions** (shown to the reviewer as unconfirmed; never written into text or record):
79 drug mentions were missed by the v6 text; 40 suggestions were made; **30 named a drug that
was said and missed** (coverage 0.38, Wilson 95% [0.28, 0.49]); **10 were wrong** (precision
0.75, Wilson 95% [0.60, 0.86]). Controls received no suggestions.

| Criterion | Result |
|---|---|
| 1. Paired CER interval below 0 | pass |
| 2. Numbers (152 ≥ 127) and negation (11 ≥ 9) not worse | pass |
| 3. No invented drugs / false rows in the record (0, 0) | pass |
| 4. Controls: empty text, no suggestions | pass |
| 5. Suggestion coverage ≥ 0.30 (0.38) | pass |
| 6. Suggestion precision ≥ 0.75 (0.75) | pass, at the threshold |

## Read before relying on this

- **All 10 wrong suggestions are "zinc", all on white-noise clips** (8 clips; zinc was never
  said in any of them). A reviewer would see a spurious "possible: zinc?" on most noisy
  recordings. Removing zinc from the suggestion list would have made every remaining suggestion
  correct **here**, but that would be tuning on this round's results; it needs its own test.
- **The record itself gains little from text alone** (missing rows 79 → 75). The drug-name
  benefit depends on a reviewer listening and accepting a correct suggestion, which is not
  measured. Suggestions point to the right drug for about 4 in 10 missed mentions.
- The current app model did unusually badly on these conversations (47% CER vs 32–34% on the v4
  and v5 sets); the v6 text was close to its earlier level (22–23%).
- Third round on the question; the precision pass is at the threshold and its interval reaches
  0.60.
- The new recognizer gives no word timings, so per-field audio snippets would need another way
  to locate the audio (or be shown as whole-recording playback).

## Integration into the main app (after this evaluation)

The app's recognizer is now `integration/speech_v6.py` (default; `MAATUMITRA_ASR_ENGINE=whisper`
restores the earlier model). It calls the exact v6 functions, and
`integration/tests/test_speech_v6.py` checks that it reproduces the committed v6 outputs
(text and suggestions) on three clips, including a wrong "zinc" suggestion and a control.
Suggestions are stored beside the transcript (`<encounter>.suggestions.json`), served by
`GET /records/{id}/drug-suggestions` through the protected transcript route (pharmacist and
researcher roles refused; hidden records stay hidden), and shown on the review screen as
"Possible drug names (unconfirmed)". They are never written into the transcript or the record.
The real audio → API → database test passed with the new recognizer (2.95 s for the test clip
on this PC); fields have no audio timings, so per-field playback shows "no timing available".

Not covered by the v6 criteria, and worse than the previous model on this set: units found
42 → 36 of 94; extra negation words 2 → 4.
