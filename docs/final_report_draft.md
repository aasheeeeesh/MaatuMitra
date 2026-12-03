# MaatuMitra — class prototype and experimental report

**14 November 2026.** Synthetic-data sandbox; not native Kannada-validated or clinically validated. Native Kannada review, qualified clinical review and real-user evaluation are future work by agreement with the project team. This report separates working software from scientific performance.

## 1. Background — 10-mark rubric category

Antimicrobial resistance makes infections harder to treat. WHO identifies antimicrobial misuse/overuse and gaps in appropriate access as drivers, and describes primary care and community engagement as important parts of the response. These facts motivate studying better documentation and bounded antibiotic-awareness information. They do not establish that this prototype reduces resistance or improves prescribing. Sources: [WHO AMR fact sheet](https://www.who.int/news-room/fact-sheets/detail/antimicrobial-resistance), [WHO primary health care policy brief](https://www.who.int/publications/i/item/9789240111929) (accessed 14 November 2026).

MaatuMitra studies a Kannada voice-scribing workflow for ASHA household visits, nurse/physician consultations and pharmacist dispensing. A selected synthetic patient's identity comes from authenticated database context; clinical fields carry evidence spans into the transcript. A deterministic verifier flags inconsistencies, and a physician must explicitly review before final saving. This addresses documentation and information access as a research problem, without diagnosing or recommending a dose.

## 2. Hypotheses — 10 marks

The preregistered thresholds in `docs/hypothesis.md` were committed before the test run and were not changed after outcomes were seen.

| Hypothesis | Prespecified target | Observed conclusion |
|---|---|---|
| H1: verifier | >=95% critical planted errors flagged and <=20% error-free fields flagged | **Not met:** transcript-error field catch rate 510/1,545 = 33.01%, Wilson 95% CI 30.71–35.39%; review burden 212/1,016 = 20.87%, CI 18.48–23.47% |
| H2: ASR comparison | Paired candidate-minus-baseline CER CI excludes zero below zero | **Met on this small synthetic subset:** eight paired clean files, CER difference -0.6866, bootstrap 95% CI [-0.8538, -0.4944]; limited to this sample |
| H3: access control | Zero unauthorized successes among >=500 expected-denial cases | **Met in automated sandbox tests:** 0/1,642 expected denials; 1,757 total cases; zero unexpected denials/integrity failures; rule-of-three upper bound approximately 0.18% |
| H4: counselling | >=90% correct in-scope retrieval, >=95% out-of-scope refusal, 100% dose/diagnosis refusal, every answer cites a card | **Not established:** exploratory historical test questions had 6/10 correct in-scope retrieval, 14/14 out-of-scope and 10/10 dose/diagnosis refusals; question inspection contaminates a clean held-out claim |

The overall dangerous-error rarity claim is unsupported. The text-only verifier misses many corrupted-transcript errors. A post-hoc audit of saved v2 extraction outputs found 10 critical field errors among 6,105 scored fields; three were routed to review and seven were not. The latter is 1.15 per 1,000 fields, with Wilson 95% upper bound 2.37 per 1,000, above the prespecified 1/1,000 threshold. This post-hoc analysis is gold-text extraction, not a measured full ASR-to-clinical-outcome rate. Broad/cannot-verify flags count as routing and do not prove specific error detection.

## 3. Dataset — 10 marks

The repository contains 59 synthetic templates, 592 synthetic conversations, structured gold labels, a 34-drug lexicon and generated speech. There are 328 development and 264 frozen test conversations. Development rules were tuned on the development split; do not treat development accuracy as generalisation. The family split has ten held-out template families. Variants of one conversation stay in the same split. Some structural overlap across template families is measured and reported in the frame-overlap tables.

The final text evaluation used all 264 held-out conversations. The speech comparison used eight IDs selected with fixed seed 20261114 before looking at their results, one clean file each, on a held-out pitch-shifted TTS voice. This voice comes from the same TTS speaker and is not an independent human speaker. Eight paired files are a small feasibility sample. Test noise/speed ASR performance was not measured. Development ASR tables retain separate source/noise/voice slices. No public-real speech is included in the refreshed ASR analysis; historical public-speech assets/results remain in the snapshot for provenance.

The test lock was preserved. On this Mac, 2,112 clean/noise files regenerated with matching hashes. A speed variant did not match under the current FFmpeg build, so it was not accepted and no hash was changed. The held-out speech sample uses existing hash-verified clean files. The first test invocation completed text/verifier evaluation and failed before ASR because a tokenizer-only cache was mistaken for a complete model. A separately logged infrastructure continuation downloaded the missing pinned weights and ran the unchanged sample/settings. No scientific rule or threshold was tuned after test inspection.

All language, labels and cards need independent review. The helper's earlier question inspection is disclosed in `docs/HELDOUT_PROTOCOL.md`; its existing test numbers are exploratory. No patient data or real-participant study was used for the new experiments.

## 4. Feasibility — 10 marks

The live app runs locally at http://127.0.0.1:8501 with FastAPI, PostgreSQL 16 and a pinned CTranslate2 Kannada speech model. It accepts a synthetic PCM WAV, checks role/patient access, transcribes it, validates an evidence-linked record.v2 draft, stores encounter-bound audio/transcript, runs verification, and opens human review. The physician save endpoint requires a stored verdict and per-flag resolutions; the client cannot supply a forged all-pass verdict. Server-side row-level security and audit checks restrict access.

The complete software workflow was tested with actual local speech inference and real PostgreSQL: draft before approval, stored audio/transcript, simulated explicit confirmations, saved approver, role denial and other-facility denial. Simulated confirmations test the gate; they are not actual clinician approval. Backend tests and the independent access-case executions run on synthetic users. The same AI-assisted project produced policies and expected cases, so an independent security audit remains future work.

The baseline was `Systran/faster-whisper-small` revision `536b0662742c02347bc0e980a01041f333bce120`; the candidate was `ARTPARK-IISc/whisper-small-vaani-kannada` revision `65a803da247c0727bbd254b3c421046a60dd140b`, converted locally to int8. On the eight test files, mean CER was 1.0050 for baseline and 0.3184 for the candidate. CER can exceed 1 when insertions dominate. Candidate exact-token negation recall was 5/9, numbers 8/17, units 5/15 and drug names 0/11. Exact matching is sensitive to spelling/transliteration; these are not clinical error rates. Better average CER is insufficient for clinical safety.

The model ran on a Mac ARM CPU with eight logical CPUs, two inference threads, without GPU. Candidate latency p50/p95 was about 8.45/20.99 seconds on this small sample; background work may affect latency, so it is not a controlled speed benchmark. The application uses local compute and public model downloads, with no paid cloud/API calls. This statement does not estimate hardware, electricity, student labour or AI coding subscription cost.

Normal counselling mode serves reviewed cards only and currently abstains. Explicit class-demo mode permits clearly labelled draft cards and retains dose/diagnosis refusal. There is no claim of clinically approved Kannada education.

A fresh Git checkout installed the locked base dependencies from cache and successfully ran `make eval`, regenerating development tables while opening zero test files. Lint, formatting, fixture/schema tests, a dependency audit and a redacted history secret scan are recorded in the verification artifacts. Tornado was upgraded to 6.6.1 after the audit found a vulnerability in 6.6. Two exact historical Streamlit widget-name false positives are narrowly allowlisted in `.gitleaksignore`. GitHub CI configuration exists, including a database job, but hosted execution has not been verified in this session.

## 5. Presentation — 10 marks

Use `docs/DEMO_SCRIPT.md` for the five-minute walkthrough. Show both a successful draft/review/save flow and a failed safety case. Keep the spoken conclusion precise: the project demonstrates a working, reproducible synthetic prototype with enforced review/access controls, while the proposed rare-error target fails. Explain sample sizes, confidence intervals, speech limitations and future validation rather than claiming clinical benefit.

The result tables, five plots and failure gallery are in `results/m7_eval/test/`. Development results are in `results/m7_eval/dev/`. Fresh E5 results are in `results/m5_backend/`; actual audio workflow verification is in `results/integration/live_audio_summary.json`; the post-hoc natural-error routing audit is in `results/integration/test_natural_review.json`. Keep these populations distinct.

## Remaining future work and ownership decisions

Obtain native Kannada and qualified clinical review; collect a genuinely unseen, consented speech/usability dataset; improve drug/negation recognition and clinically relevant critical-error detection on new development data; evaluate a second genuinely independent ASR signal; repeat a preregistered experiment on a new untouched test set after changes; independently audit access policy/consent/privacy risks. Validate phones, microphones and long visits, and resolve cross-platform speed-audio reproduction. A broader local-LLM comparison remains optional and stale outputs are not scored as fresh results. The project owners must choose a repository licence before public redistribution; third-party notices remain applicable.

## Final release verification

The final complete suite passed **1,491 tests with zero skips**. Ruff lint and formatting passed. The live login was also exercised through Streamlit AppTest against the actual local API. Machine-readable verification is in results/integration/release_verification.json. These are software checks; they do not substitute for native Kannada or clinical review.
