# Dataset card — MaatuMitra synthetic corpus

## Intended use

A class sandbox for testing transcription, extraction, verification and access-control behaviour. No patient data. Not for estimating disease prevalence, choosing treatment, validating clinical safety or evaluating real-world Kannada usability.

## Composition and provenance

- 592 conversations rendered from 59 templates, with a 34-drug lexicon and structured labels.
- DEV: 328 conversations, 12 template families; 173 with negation and 169 with Latin-script code switching.
- Original TEST: 264 conversations, 10 template families; 155 with negation and 180 code switched.
- Source/reference: machine-written synthetic script intent. The script is not independently verified against every TTS utterance. Kannada and clinical labels are not native/clinician-validated.
- MMS-TTS has one speaker. A pitch-shifted copy is a changed acoustic condition, not a genuinely independent speaker. Noise/speed variants of a sentence are correlated.
- Historical public FLEURS assets are retained as provenance; refreshed project ASR evaluations use synthetic speech only.

## Mechanical audit (post-publication)

The current audit is reproducible with `python -m integration.dataset_audit_v2`; raw outputs are under results/v2/.

- No shared conversation IDs or template-family IDs across DEV/TEST.
- All 592 gold.v2 records pass mechanical schema/evidence-span validation (zero invalid records).
- Frozen files on disk retain their expected hashes; no failed hash was changed.
- No exact normalised transcript duplicates cross the split. Template-family separation alone is still not a guarantee of lexical independence.
- Test-turn frames: 57 unseen, 15 reused from DEV, 11 slot-only. These are template turns, not conversations. Reused wording limits the strength of “unseen language” claims.
- The original-byte files still absent at 520 frozen test paths have separately versioned current-platform rebuilds. In total, 855 previously missing variants were regenerated: 177 matched their original hashes and 678 received v2 hashes, including platform-dependent DEV noise. All indexed variants are locally available through the original path or the v2 mapping; regenerated audio is not silently counted as a successful ASR test. See results/v2/audio_regeneration.json.

## Dataset units and metrics

Keep text conversations, audio variants, fields, planted mutations and access cases separate. A 264-conversation extraction result is not 264 real-audio ASR tests. Report each metric's own denominator and source. Bootstrap decoder differences by conversation so clean/noisy copies do not inflate the independent sample size. Report both mean CER and critical-term counts; do not convert 1-CER into “clinical accuracy.”

## Versioning, exposure and labels

The original test experiment is published and now exposed. It is retained unchanged for reproducibility, not reused as an untouched test after changes. New decoder choices use DEV only. Any further evaluation states whether it uses new audio, new wording, new speakers or merely a changed decoder on exposed material. New data and new frozen protocols receive their own version, hashes and exposure log.

## Licensing and consent

Synthetic participants are not real people and no real participant consent is claimed. Model/dataset/font licences are catalogued in docs/licences.md; unresolved terms are marked unverified. Public redistribution requires the owners' repository-licence decision and attention to third-party terms. No source or dataset ownership is transferred merely because it is used in this project.

## Known biases and necessary future review

Limited generated grammar, synthetic pronunciation, one underlying TTS speaker, template structural overlap, incomplete clinical diversity, exact-match spelling sensitivity and a shared AI-assisted authoring process. Native Kannada and qualified clinical review, independent speakers and a real consented user study remain future work. Human correction must create a reviewed revision; it must not silently relabel a frozen test result.
