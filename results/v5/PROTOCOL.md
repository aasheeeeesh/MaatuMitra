# Round v5 — testing two fixes for the v4 failures (pre-registered)

Written and committed **before** the v5 plan file, any v5 decoding, or any v5 output exists
(2026-11-16, parent commit `3849d78`). This is the **second** decoding round for this
question (v4 was the first; its confirmation failed 2 of 6 criteria — `results/v4/vocab/RESULTS.md`).
Reports must say that two rounds were run.

## Why these fixes

Both were designed from the v4 failure analysis, which used v4 selection **and** v4
confirmation outputs. That is why v5 uses only conversations not used in v4.

- **Fix A — rejoin split words (orthographic, deterministic).** Kannada dependent vowel signs,
  virama, anusvara, visarga and nukta (U+0C81–U+0C83, U+0CBC, U+0CBE–U+0CCD, U+0CD5–U+0CD6,
  U+0CE2–U+0CE3) can never begin a word, so whitespace directly before one is a decoding
  artefact and is removed. It adds no characters. Applied to every IndicConformer output in v5
  (greedy and beam alike). Not applied to the current app model, which is compared unchanged.
- **Fix B — no very short drug names in the bias list.** Names with fewer than **4** Kannada
  grapheme clusters (spaces ignored) are excluded from biasing. With the current lexicon this
  removes only zinc (ಜಿಂಕ್, 2 clusters; next shortest: 5), giving **V33**. Zinc can still be
  recognised by the model, just not boosted.

## Data

From the 80 DEV conversations that have mms_kan_base audio, the 27 used in v4 are excluded,
leaving **53**. Their earlier exposure, checked before writing this: data inventory and
regeneration lists (no outputs); text-level extraction/verifier runs on reference text (all
DEV is in-sample for those rules, already disclosed); 22 of them were transcribed in the
2026-11-12 Whisper dev benchmark (Whisper models only). **None was used to choose any
IndicConformer or vocabulary setting.** 19 noisy clips stored "on demand" were rebuilt with
`m1_data audio-materialise` and matched their indexed SHA-256 before use.

The v5 plan (seed **20261117**) draws, per category present (a b c e f g h i; category d has
none left): confirmation = 2 per category + 2 extra from the largest categories = **18
conversations**; selection = 1 per category + 1 extra = **9 conversations**; the remaining 26
stay in reserve, unused. Each conversation contributes its `clean` and `white_snr10` clips;
the same 2 non-speech controls are added to each phase. Written to `results/v5/plan.json` with
every audio and reference SHA-256.

## Selection grid (v5 selection clips only)

All from one IndicConformer model output per clip (same model, features and beam settings as
v4: width 128, `token_min_logp=-12`, `beam_prune_logp=-15`):

| id | decoder | vocabulary | weight | Fix A |
|---|---|---|---|---|
| `greedy_a` | greedy | – | – | yes |
| `beam_a` | beam | – | – | yes |
| `v34_w20_a` | beam | V34 (v4 frozen list) | 20 | yes |
| `v33_w{15,20,25,30}_a` | beam | V33 | 15, 20, 25, 30 | yes |

Selection rule: identical to v4 (`results/v4/vocab/PROTOCOL.md`) with `greedy_a` and `beam_a`
in place of `greedy` and `beam`: eligibility (controls empty; drug-name extras ≤ 1; false
medication rows ≤ `beam_a` + 1; CER ≤ `greedy_a` + 0.02; number and negation hits ≥
`greedy_a`), then most drug hits → fewest missing medication rows → lower weight → V33. Gain
gate: drug hits ≥ `greedy_a` + 4 and fewer missing rows than `greedy_a`, else stop and keep the
current app model. The choice is frozen in `results/v5/frozen.json` before confirmation.

## Confirmation and deployment criteria

The frozen v5 setting vs the **current app model** (`whisper-small-vaani-kannada`, beam 3,
unchanged) on the 36 v5 confirmation clips + 2 controls, on this PC. The six criteria are
**exactly** those of `results/v4/vocab/CONFIRMATION.md` (missing rows ≤ 0.8 × current; false
rows ≤ current + 1 and invented drugs ≤ 2; more drug names; paired per-conversation CER 95%
interval below 0; numbers and negation not worse; controls empty). All six must hold to
change the app's recognizer.

## Limits stated in advance

Second round on the same question (more chances of a lucky pass). One synthetic voice,
DEV-only, small samples (18 / 36 clips), references not native-validated. Fix B makes zinc
harder to *boost*, so zinc recall may fall. Passing would justify a labelled change to the
demo's recognizer with mandatory human review — not clinical reliability.
