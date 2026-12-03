# MaatuMitra — class submission, v3

16 November 2026, updated 21 November (rounds v7-v8) · Synthetic research prototype · Seven members · Five-minute presentation

This revision supersedes v2 (`docs/CLASS_REPORT_V2.md`) for speech recognition and the live demo.
The original frozen results, the research case and the dataset card in v2 are unchanged and remain
the reference for those parts. Nothing here is native-Kannada or clinically validated.

## Abstract

MaatuMitra turns synthetic Kannada visit audio into an evidence-linked draft record that a
physician must review before saving, with role-based access enforced in PostgreSQL. v2 used a
Kannada-adapted Whisper model; drug names were almost never recognised and medication entries
went missing from records. v3 tested replacements in three pre-registered development rounds on
data never used for the earlier choices. Writing drug-name-biased text into the transcript
recovered many drug names but substituted **wrong** drugs on noisy audio (both v4 and v5 failed
their criteria). The adopted design (v6) keeps the transcript **unbiased** — IndicConformer with
plain decoding — and shows drug names only as **unconfirmed suggestions** for the reviewer. On 52
unused development clips it halved character error (47.3% → 23.2%), introduced no invented drugs
into records, and correctly suggested 30 of 79 drug names the text missed (10 suggestions were
wrong, all "zinc"). It passed all six pre-registered criteria, one exactly at its threshold.

**Update, 21 November.** A data defect was found: the text-to-speech audio never spoke doses
written as digits ("500 mg"), so no model could recognise them; new audio speaks them (gold text
unchanged). Two more pre-registered rounds followed. **v7 failed** (beam search and formatting
gave no real word-error gain on new conversations; a Kannada Wikipedia language model harmed
negation). **v8 passed all seven criteria**: the same language model may correct ordinary words
but can never change a negation, number or unit. On 40 never-used conversations it lowered
punctuation-free word error from 35.0% to 28.7% (paired difference −7.0 points, 95% CI
[−10.1, −4.2]; −4.6 points without the formatting step), found more numbers (125 → 134) and
units (26 → 39, no extras), and invented no drugs. v8 now runs in the main demo.

## What changed in this revision

| Rubric area | Concrete change | Evidence |
|---|---|---|
| Hypothesis /10 | Five pre-registered rounds with fixed pass/fail rules committed before any output, including three honest failures | `results/v4/vocab/`, `results/v5/`, `results/v6/`, `results/v7/`, `results/v8/` (`PROTOCOL.md`, `RESULTS.md` in each) |
| Dataset /10 | Every round used DEV conversations not used for earlier decisions; a digit-audio defect found, documented and fixed without changing gold text; audio SHA-256-verified | Plan files with every audio/reference hash; `integration/asr_v7_data.py` |
| Feasibility /10 | v8 recognizer in the main app; local Wikipedia language model, no paid services; drug suggestions served under the same access rules as transcripts | Live audio → API → database test; 1,560 software tests |
| Presentation /10 | Updated slides with real screenshots of the new review screen; failures shown, not hidden | `deliverables/MaatuMitra-submission-v3.pptx` |

These are submission improvements, not marks.

## Original hypotheses (unchanged)

The frozen results in v2 still stand: H1 failed (510/1,545 = 33.0% of planted critical transcript
errors flagged; target ≥95%), H2 was met on 8 paired clips for the earlier model change, H3 had
0 unauthorized successes in 1,642 expected denials, and H4's in-scope criterion failed. v3 does
not re-run the frozen test split.

## Why another recognizer study

On the selection clips used before, the deployed Whisper model found **0 of 20** drug mentions
exactly. In example `m1-b3-000` (8 words, 14.1% CER, 75% WER) the paracetamol entry vanished from
the record. Two candidates from the Mac handoff — IndicConformer 600M (Kannada CTC head) and a
Kannada FastConformer — roughly halved character error, but still missed drug names (2/20 and
0/20). The open question was how to recover drug names **without inventing them**.

## Method common to all rounds

- **Data:** synthetic DEV conversations, each as a clean clip and a white-noise (SNR 10 dB) clip,
  plus two non-speech controls (silence, noise). One TTS voice; references are script intent.
- **Pairing:** every comparison ran both systems on the same files on one machine (Windows 11,
  i7-12650H CPU). Re-running the Mac selection set here showed that the same model files can
  give different transcripts on another CPU (8–9 of 20 identical), so cross-machine numbers are
  never mixed.
- **Measures:** corpus CER and WER; exact drug/number/unit/negation hits and *extras* (words
  output that were not said); missing and false medication rows against gold labels; controls;
  paired per-conversation CER with a bootstrap 95% interval.
- **Pre-registration:** each round's protocol, plan and selection/deployment rules were
  committed to git before any of that round's outputs existed. One infrastructure interruption
  (a Windows path-length error after 3 of 38 v4 confirmation entries) is recorded; outputs were
  not inspected before completion.

## Results by round

| Round | Design tested | Data (unused before) | Outcome |
|---|---|---|---|
| v4 | IndicConformer + beam search biased to a fixed 34-drug list, written into the text | 9 conversations to select, 18 to confirm | **Failed 2/6**: 2 invented drugs ("zinc"); numbers 73 → 69 |
| v5 | v4 plus two fixes: rejoin words split before a vowel sign; drop very short names | 9 + 18 new conversations | **Failed 2/6**: 2 wrong drugs (cefuroxime → cephalexin, diclofenac → zinc); numbers 64 → 63 |
| v6 | Unbiased text; biased decode used **only** for reviewer suggestions | 26 reserve conversations (52 clips) | **Passed 6/6** (suggestion precision exactly at its 0.75 threshold) |
| v7 | Beam search, script repair, written form; Kannada Wikipedia language model (new audio with spoken digits) | 80 used to select, 40 never recognized to confirm | **Failed 5/7**: word-error gain not shown (−0.4 points, CI [−2.5, +1.8]); the language model was excluded for harming negation |
| v8 | Language model allowed only outside negation/number/unit regions; repair; written form | 120 used to select, 40 more never recognized to confirm | **Passed 7/7**; now in the app |

Five rounds were run on the same question, which raises the chance of a lucky pass; this is
disclosed in every round's results file.

**v6 in detail** (52 speech clips + 2 controls):

| Measure | Previous model (Whisper) | Deployed v6 text (IndicConformer) |
|---|---|---|
| Character error | 47.3% | **23.2%** |
| Word error | 87.6% | **51.4%** |
| Drug names in the text | 3 / 86 | 7 / 86 |
| Invented drugs / false medication rows | 0 / 0 | **0 / 0** |
| Numbers found | 127 / 188 | **152 / 188** |
| Units found | 42 / 94 | **36 / 94** (worse) |
| Negation words found / extras | 9 / 18, 2 extra | 11 / 18, **4 extra** |
| Medication rows missing | 79 | 75 |
| Record fields matching gold | 34 | 46 |
| Latency p50 / p95 (16 s median clip) | 9.5 s / 14.3 s | **3.1 s / 5.0 s** |

Paired per-conversation CER difference (v6 − previous, n = 26): −0.282, 95% interval
[−0.375, −0.193]. Drug suggestions: 30 of 79 missed drug mentions correctly suggested (coverage
0.38, Wilson 95% 0.28–0.49); 10 of 40 suggestions wrong (precision 0.75, 0.60–0.86), all "zinc" on
noisy clips; no suggestions on the controls.

**v8 in detail** (40 never-recognized conversations, 80 speech clips + 2 controls, new audio
with spoken digits, so not comparable with the v6 table above):

| Measure | Previous model (Whisper) | v6 text | **v8 (deployed)** |
|---|---|---|---|
| Word error, primary (punctuation kept) | 94.2% | 48.1% | **42.7%** |
| Word error, punctuation removed | 80.2% | 35.0% | **28.7%** |
| Character error | 44.4% | 20.1% | **18.2%** |
| Drug names in the text | 0 / 82 | 2 / 82 | 3 / 82 |
| Numbers found / extra | 121 / 17 | 125 / 15 | **134 / 9** |
| Units found / extra | 33 / 3 | 26 / 6 | **39 / 0** |
| Negation words found / extra | 29 / 19 | 31 / 19 | 31 / 19 |
| Medication rows missing / false | 80 / 0 | 78 / 0 | 77 / 0 |
| Record fields matching gold | 25 | 40 | **52** |

Paired per-conversation differences, v8 − v6 (n = 40, 10,000 bootstrap resamples): word error
without punctuation −7.0 points [−10.1, −4.2]; the same without the written-form step −4.6
[−7.4, −2.2]; primary word error −6.2 [−9.1, −3.5]; character error −1.7 [−3.7, +0.05] (not
worse, but the gain is not shown). Drug suggestions: 38 of 79 missed names correctly suggested,
38 of 39 suggestions correct.

**What v8 changes.** Two decodes of the same model output: beam search alone, and beam search
fused with a word trigram built locally from Kannada Wikipedia (`integration/kn_lm.py`; no
project text). Where they differ, the language-model words are used unless either version
contains a negation cue, number or unit, which keep the acoustic words. This fixes ordinary
words (for example ಮಾತ್ರರೆ → ಮಾತ್ರೆ, split words) without letting the language model turn
"tablet" into "only" or alter a negation, which is why the unprotected version failed in v7.
Then script repair (a vowel sign may follow only a consonant) and the written form (doses as
digits before a unit; mg, ml, tablet, injection, fever, ok in Latin letters, as the notes write
them). About a third of the gain is this formatting step; it is reported separately.

## Why word error differs between rounds

The deployed text's word error rose from round to round (primary WER 44.6% in v4, 50.7% in v5,
51.4% in v6). The model and settings did not change; the clip sets did. Rounds should therefore
be compared **within** a round (previous vs new model on the same clips), never across rounds.
Reproduce with `uv run python -m integration.asr_round_mix` (`results/v6/round_mix.json`;
punctuation removed, so values are lower than the primary WER).

| | v4 | v5 | v6 |
|---|---|---|---|
| Speech clips | 36 | 36 | 52 |
| Reference words per clip | 15.6 | 15.2 | 19.2 |
| Drug mentions per 100 words | 7.1 | 7.3 | 8.6 |
| Reference words in Latin script | 5.0% | 7.7% | 7.0% |
| WER, new model | 29.5% | 36.4% | 39.4% |
| WER, previous model (same clips) | 62.9% | 56.2% | 76.7% |

| Conversation type (template) | WER, new model, pooled | Clips v4 / v5 / v6 |
|---|---|---|
| d — no antibiotic for a cold | 8.7% | 4 / 0 / **0** |
| a — ASHA fever/cough | 19.0% | 4 / 4 / 4 |
| h — follow-up | 19.3% | 4 / 4 / **0** |
| f — nurse symptoms | 25.0% | 4 / 4 / **0** |
| i — negation traps | 27.7% | 4 / 4 / 6 |
| e — pharmacist | 37.9% | 4 / 6 / **20** |
| g — physician (English-heavy) | 43.2% | 4 / 6 / **12** |
| c — stopped early | 47.5% | 4 / 4 / 2 |
| b — answers across turns | 59.4% | 4 / 4 / **8** |

v4 drew two conversations from every category; v5 drew from what remained; v6 used the remaining
reserve, which held mostly the large and harder pharmacist and physician groups and none of the
three easiest categories. v6 clips are also longer and denser in drug names. The previous model's
WER rose on the same v6 clips too (62.9% → 76.7%), which a worse new model would not explain.
English words in Latin script, which the Kannada-only model cannot output, are a small and similar
share in every round.

## What is not improving

After v8: negation is unchanged by design (31 of 64 found). A post-hoc check (not
pre-registered; `results/v8/negation_variants.json`) shows that 13 of the 33 misses and 13 of
the 19 extras are only the colloquial spelling ಇಲ್ಲಾ written as ಇಲ್ಲ (the same word "no");
counting them as one gives 44 of 64 found and 6 extras, equally for v6 and v8. The other 20
misses (for example ಬೇಡ "don't", ಕೂಡದು "must not") are real errors. Drug names in the text barely moved
on new conversations (2 → 3 of 82); without the formatting step character error is slightly
worse than v6 (20.6% vs 20.1%); the paracetamol example is still not solved. On the v6 set,
compared with the previous model on the same clips:

- **Units found fell** (42 → 36 of 94), and **extra negation words rose** (2 → 4).
- **Drug names in the text barely moved** (3 → 7 of 86); most missed names are reachable only
  through unconfirmed suggestions (30 of 79).
- **The record itself barely improved:** missing medication rows 79 → 75.
- **The paracetamol example (`m1-b3-000`) is still not solved.**
- Word error is still about half of all words (51.4%).
- The primary verifier hypothesis (33% of planted critical errors caught) was not re-tested and
  still fails.
- New issues: spurious "zinc" suggestions on noisy audio, and occasional malformed Kannada
  (a dependent vowel sign left without its consonant).

## Interpretation

- **Biasing text toward a drug list is unsafe as a silent replacement.** It turns a visibly
  garbled name, which a reviewer notices, into a clean-looking wrong drug, which a reviewer may
  miss. Across v4 and v5, 4 of 72 confirmation clips (all noisy) received a wrong drug.
- **Suggesting instead of replacing keeps the record free of invented drugs**, but the record
  itself improves little (missing medication rows 79 → 75). The benefit depends on a reviewer
  listening and accepting a correct suggestion; that step is not measured.
- **The paracetamol example is still not solved.** With v8, `m1-b3-000` still gives
  "ತ್ಯಾರಸಿತ ಮಾಲ್" and no suggestion; the record still has no paracetamol entry.
- **A general language model needs guarding.** Kannada Wikipedia is written, formal text; in v7 it
  traded negation accuracy for fluency. v8's protection is a design constraint, not a learned
  fix; a domain language model would need legitimate spoken clinical Kannada text, which the
  project does not have.
- **New weaknesses:** units found fell (42 → 36 of 94), extra negation words rose (2 → 4), the
  plain decoder sometimes writes malformed Kannada (doubled vowel signs), and "zinc" is suggested
  spuriously on noisy recordings. None was among the v6 criteria; each needs its own test.

## Feasibility: what runs now

The main app (http://127.0.0.1:8501) uses `integration/speech_v8.py`, which calls exactly the
functions evaluated in v8; a test checks that it reproduces the committed v8 outputs, text and
suggestions, on three clips. The 450 MB language model is built once from the public Wikipedia
file (`uv run python -m integration.kn_lm`, SHA-256-checked); `MAATUMITRA_ASR_ENGINE=v6` or
`whisper` selects an earlier recognizer. Suggestions are stored beside the transcript, served by
`GET /records/{id}/drug-suggestions` through the protected transcript route (pharmacist and
researcher roles refused; other facilities get not-found), and shown on the review screen as
"Possible drug names (unconfirmed)". They never enter the transcript or the record; accepting one
means listening and editing the field by hand. The new recognizer gives no word timings, so
per-field playback says "No timing available" and the full recording remains playable. Setting
`MAATUMITRA_ASR_ENGINE=whisper` restores the previous model.

Model: `Docglasses-AI/indic-conformer-600m-sherpa-onnx-int8` revision `9fa6d9a7…` (MIT; base
`ai4bharat/indic-conformer-600m-multilingual`), CPU only, weights verified against a pinned
SHA-256. Decoder: `ctc-beam-decoder` 0.2.0 (Apache-2.0) with its bundled KenLM. Language model:
Kannada Wikipedia, `wikimedia/wikipedia` 20231101.kn (CC BY-SA 4.0), SHA-256 `48cf7050…`. No paid
services; all local.

## Verification for this revision

Full suite 1,560 passed, 1 skipped (optional transliteration package), with the live API running;
ruff lint and format clean. The real audio → recognizer → PostgreSQL → save-gate test passed with
the v8 recognizer. Software tests that supply physician confirmations test the save gate only;
they are not human or clinical review. The four experiment packages used by the new recognizer
(`sherpa-onnx`, `onnx-asr`, `ctc-beam-decoder`, `sherpa-onnx-core`) are installed but **not yet in
the lockfile**; a fresh install needs them added.

## Remaining validation work

Native Kannada review of transcripts, labels and suggestion wording; clinical review of the drug
list and cards; real, consented speakers instead of one synthetic voice; measuring whether
reviewers actually accept correct suggestions and reject wrong ones; fixing the "zinc", unit,
negation and malformed-text weaknesses in new pre-registered rounds on unseen data; a fresh
held-out test set (the original test split is already exposed).
