# MaatuMitra — class submission, v3

16 November 2026 · Synthetic research prototype · Seven members · Five-minute presentation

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
wrong, all "zinc"). It passed all six pre-registered criteria, one exactly at its threshold, and
now runs in the main demo.

## What changed in this revision

| Rubric area | Concrete change | Evidence |
|---|---|---|
| Hypothesis /10 | Three pre-registered rounds with fixed pass/fail rules committed before any output, including two honest failures | `results/v4/vocab/`, `results/v5/`, `results/v6/` (`PROTOCOL.md`, `RESULTS.md` in each) |
| Dataset /10 | Every round used DEV conversations not used for earlier decisions; exposure checked and disclosed; on-demand audio rebuilt and SHA-256-verified | Plan files with every audio/reference hash |
| Feasibility /10 | New recognizer in the main app, 3× faster on this CPU; drug suggestions served under the same access rules as transcripts | Live audio → API → database test; 1,555 software tests |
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

Three rounds were run on the same question, which raises the chance of a lucky pass; this is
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

On the v6 set, compared with the previous model on the same clips:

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
- **The paracetamol example is still not solved.** Re-uploading `m1-b3-000` to the new app gives
  "ತ್ಯಾರಸಿತ ಮಾಲ್" and no suggestion; the record still has no paracetamol entry.
- **New weaknesses:** units found fell (42 → 36 of 94), extra negation words rose (2 → 4), the
  plain decoder sometimes writes malformed Kannada (doubled vowel signs), and "zinc" is suggested
  spuriously on noisy recordings. None was among the v6 criteria; each needs its own test.

## Feasibility: what runs now

The main app (http://127.0.0.1:8501) uses `integration/speech_v6.py`, which calls exactly the
functions evaluated in v6; a test checks that it reproduces the committed v6 outputs, text and
suggestions, on three clips. Suggestions are stored beside the transcript, served by
`GET /records/{id}/drug-suggestions` through the protected transcript route (pharmacist and
researcher roles refused; other facilities get not-found), and shown on the review screen as
"Possible drug names (unconfirmed)". They never enter the transcript or the record; accepting one
means listening and editing the field by hand. The new recognizer gives no word timings, so
per-field playback says "No timing available" and the full recording remains playable. Setting
`MAATUMITRA_ASR_ENGINE=whisper` restores the previous model.

Model: `Docglasses-AI/indic-conformer-600m-sherpa-onnx-int8` revision `9fa6d9a7…` (MIT; base
`ai4bharat/indic-conformer-600m-multilingual`), CPU only, weights verified against a pinned
SHA-256. Decoder: `ctc-beam-decoder` 0.2.0 (Apache-2.0). No paid services; all local.

## Verification for this revision

Full suite 1,555 passed, 1 skipped (optional transliteration package), with the live API running;
ruff lint and format clean. The real audio → recognizer → PostgreSQL → save-gate test passed with
the new recognizer. Software tests that supply physician confirmations test the save gate only;
they are not human or clinical review. The four experiment packages used by the new recognizer
(`sherpa-onnx`, `onnx-asr`, `ctc-beam-decoder`, `sherpa-onnx-core`) are installed but **not yet in
the lockfile**; a fresh install needs them added.

## Remaining validation work

Native Kannada review of transcripts, labels and suggestion wording; clinical review of the drug
list and cards; real, consented speakers instead of one synthetic voice; measuring whether
reviewers actually accept correct suggestions and reject wrong ones; fixing the "zinc", unit,
negation and malformed-text weaknesses in new pre-registered rounds on unseen data; a fresh
held-out test set (the original test split is already exposed).
