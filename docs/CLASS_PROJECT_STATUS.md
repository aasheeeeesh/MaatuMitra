# MaatuMitra: class project status and presentation notes

Status: work in progress, 14 November 2026. This is a synthetic-data research prototype, not a clinical system. Kannada text and counselling cards are machine-drafted and have not been reviewed by a native Kannada speaker or clinician. Such review and a consented usability study are future work.

## Background

Antimicrobial resistance makes infections harder to treat, and inappropriate antibiotic use is a major driver. WHO identifies primary care and community engagement as important parts of the response. MaatuMitra investigates whether a locally run Kannada voice-scribing workflow could support documentation and bounded education; this is a hypothesis, not evidence of improved care or reduced resistance. Sources: [WHO AMR fact sheet](https://www.who.int/news-room/fact-sheets/detail/antimicrobial-resistance), [WHO primary health care policy brief](https://www.who.int/publications/i/item/9789240111929).

## Hypotheses

The preregistered targets are in `docs/hypothesis.md`. Briefly: a verifier should flag at least 95% of critical errors with at most 20% of error-free fields flagged; a Kannada ASR candidate should improve character error rate on paired held-out synthetic speech; no unauthorized access should succeed in at least 500 cases; and the helper should refuse unsafe/out-of-scope requests while retrieving the right card. These are targets, not established outcomes. A transcript-only check cannot recover spoken words absent from the transcript, so human review of audio remains essential.

## Dataset

Synthetic template conversations, labelled records and generated speech. The refreshed ASR analysis uses 36 development conversations, each with nine speech variants (324 files), from one synthetic voice; variants are correlated. Noise and speed are varied. Outputs are not native-validated. Test data are split by family and held out; the held-out experiment remains pending. This snapshot also contains historical public-speech assets and results; they are excluded from the refreshed ASR evaluation to honour the synthetic-only project scope. Some locked test audio variants are missing and must be regenerated and hash-checked before a held-out run.

## Feasibility and observed development results

The snapshot includes extraction, deterministic checks, review UI, a role-restricted database and helper modules. The review UI has a fixture-based mock mode, which does not transcribe uploaded audio. The saved development ASR outputs compare two models on the same 324 synthetic variants: mean character error rate 1.2694 for faster-whisper-small and 0.2489 for the Kannada-adapted candidate. These are development results from the prior machine, recomputed here from saved transcripts, not a new inference run. Exact-token negation recall of the candidate was 72/216; token matching is sensitive to spelling variants and is not a clinical error rate. Confidence intervals computed per file treat correlated variants as independent and can be too narrow.

In the saved development planted-transcript-error experiment, 437 of 1,491 critical errors were caught at the field, while 271 of 1,200 error-free fields were flagged. These results do not meet the proposed target and are not independent held-out estimates. In-sample extraction results should not be interpreted as generalisation. Previously saved access-matrix results report 0 unauthorized successes among 1,642 deny-expected cases (rule-of-three bound approximately 0.0018); those prior results have not been rerun against PostgreSQL in this session. The development helper answered with the correct card for 7/20 in-scope questions using TF-IDF and refused 18/18 out-of-scope and 8/8 dose/diagnosis questions in the saved small sample. These numbers are not evidence of safety in real settings. Normal mode does not serve unreviewed cards; demo mode labels them draft.

## Presentation outline

1. Problem and motivation: local-language documentation and responsible antibiotic communication.
2. System diagram: synthetic audio -> ASR -> evidence-linked fields -> checks -> human review -> role-restricted storage; counselling cards and refusal alongside.
3. Hypotheses and synthetic dataset: development versus frozen test, one voice, no real patient data used for this evaluation.
4. Demonstration: explicitly show fixture-based mock mode and human approval; do not present it as a live speech-to-database run.
5. Results and failures: paired ASR development comparison, weak negation recall and verifier catch rate; access results are historical until rerun.
6. Feasibility and future work: complete live integration, reproduce database tests and held-out experiment, obtain native Kannada and clinical review, and run a consented usability study.

## Outstanding work

- Complete and test the actual audio-to-ASR-to-record-to-database flow; mock mode is not that flow.
- Start a disposable PostgreSQL 16 instance and rerun role/access and save-gate tests, including research consent and export checks.
- Regenerate missing locked synthetic test-audio variants, finish test-run tooling, finish audits, then perform and log the guarded test evaluation once.
- Investigate verifier and ASR errors, recheck confidence intervals by conversation/template family, rerun development experiments and preserve negative results.
- Obtain native Kannada and qualified clinical review of all language, cards and safety rules as future work; conduct a consented user study before making usability claims.
- Check licences and dependencies, run the secret scan, verify a fresh setup, and write a final report after the held-out run. The old report, agent reviews and historical public-speech results must not be represented as independent validation.

## Verification on 14 November 2026

- Python 3.11, locked base dependencies on macOS: full pytest run **1,355 passed, 124 skipped, 1 warning**. Skips include PostgreSQL and live-service-dependent tests. Ruff passed.
- 199 extraction-module tests passed; 328 development record.v2 outputs validated. Integration boundary checks sampled development outputs with zero mismatches.
- The UI fixture mock run passed its own checks for 18 records. This is not a live audio transcription test.
- The development report was regenerated from existing results and reported zero test files opened. The split-lock check passed with warnings for missing generated audio variants.
- Docker client exists but Docker Desktop/daemon was unavailable on this machine; no PostgreSQL security or full live end-to-end tests were rerun.


## Runtime integration update (14 November, continued)

The live authenticated audio-upload route and UI wiring are now implemented, with a combined API/UI launcher. A pinned local Kannada model completed real inference on one synthetic development WAV. The upload/UI test selection passed 178 tests (3 live-service skips), and the audio/ASR/upload selection passed 30 tests. Database-backed verification is still pending: native PostgreSQL 16.16 compiled and its source checksum was verified, but the Codex sandbox denies the shared-memory system call needed to initialise it. Run the supplied `start-maatumitra-db.command` in Terminal to start the project database. Native language and clinical review remain future work.

2,112 held-out clean/noise files have now been regenerated and verified against their original hashes. A speed variant differs under the current FFmpeg version; the frozen test hashes have been preserved and held-out model evaluation has not been run.
