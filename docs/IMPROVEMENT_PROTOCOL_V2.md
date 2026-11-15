# Successor improvement protocol (15 November 2026)

The v0.1.0-class-prototype tag and its published test results remain unchanged. The original held-out corpus has now been inspected. No result obtained after tuning against exposed material will be described as a new untouched test result. Native Kannada/clinical review and real-user work remain future work; no score is guaranteed.

## Development comparison, fixed before inference

Use a seed of 20261115 to choose one available synthetic DEV conversation from each category a–i. Compare clean and white-noise SNR 10 dB files, plus two physically generated non-speech controls (silence and white noise). All three decoders use the same pinned Kannada model, int8 CPU, 2 threads, temperature 0, no previous-text conditioning, word timestamps enabled:

1. greedy, no prompt;
2. beam size 3, no prompt;
3. beam size 3, a fixed general drug glossary derived from the existing lexicon, never the reference for a particular case.

Report CER, grapheme CER, WER and critical-term counts separately for clean/noise. Report unsupported drug/number/unit/negation mentions and non-speech hallucinations. Compare on paired files and bootstrap by conversation, not by correlated audio variants. Model probabilities are uncalibrated confidence proxies. Validate Unicode character offsets and timestamp alignment; unmatched letters retain null timing/confidence.

Select a deployment decoder only if critical-term preservation improves without increasing unsupported drug mentions/control hallucinations, and report latency and uncertainty. An unsuccessful candidate is retained as a negative result. Confidence thresholds, if introduced, are selected on DEV only, with missed/deleted reference terms separately counted so confidence cannot hide omissions.

## Other improvements

### Development follow-up fixed after the first three DEV runs

The first runs generated words on non-speech controls. Add one fourth DEV configuration, beam size 3 with faster-whisper's bundled Silero VAD enabled, no glossary; keep every other setting and the 20 input files identical. This is a DEV follow-up motivated by observed control failures, not a new confirmatory test. Report nonempty control outputs explicitly, not only critical-term hallucinations. Do not claim a validated speech detector from two controls.

Audit provenance, split overlap, label/evidence integrity and slice coverage. Improve AMR background with primary WHO/ICMR sources, preserving their population limitations. Extend controlled development challenge cases to test multiple medications, changes in numbers/units, speaker/negation attachment and missing evidence. Any new prospective test protocol is frozen and committed before its generated outputs are inspected; shared template/model authorship and lack of native review are disclosed.

Improve the human review workflow and role-specific interfaces with database-backed tests. Produce a five-minute, seven-speaker presentation, with seven main slides, source notes, a short technical appendix and viva questions. Report what changed, what was measured, what failed and what remains unvalidated.

## Recorded deployment decision after DEV follow-up

VAD trimming rejected both controls but worsened speech CER (49.91% vs beam3 37.62%). Use the bundled speech detector only as a reject-wholly-undetected-speech gate; retain the full file for beam3 decoding. This was selected after DEV inspection, not prespecified confirmatory evidence. The gate accepted 18/18 DEV speech files and rejected 2/2 controls. Critical medication recall remains 0/20, so mandatory explicit human audio review remains necessary. The confidence audit keeps 52/90 unmatched reference critical tokens visible for beam3; only three wrong emitted critical tokens had probability proxies and none were below 0.6. Keep the threshold explicitly UNTUNED.
