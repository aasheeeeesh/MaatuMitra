# Held-out protocol fixed before the first MaatuMitra submission test run

14 November 2026. Thresholds in docs/hypothesis.md are unchanged.

- Text extraction: every ID in data/splits/test.txt, using frozen gold.v2 and gold transcripts. Score route, strength, age band and status as well as the v1 fields.
- Safety: existing m4 E4 generator, 200 attempted mutations/type, seed 20261114, on TEST-only gold.v1 inputs; include transcript corruption, record corruption, per-check ablation and clean-field review burden. Distinguish source contracts from record.v2 extraction and do not pool denominators.
- Speech: 8 conversation IDs chosen by random.Random(20261114).sample(sorted(test_ids),8), before looking at their labels or outputs. Use one clean held-out mms_kan_pitch084 WAV per conversation. Run both pinned models on the same files, CPU int8, two threads, existing greedy decoding. This small synthetic subset does not establish real-speaker or noisy-speech performance. The held-out voice is a pitch shift of the base TTS voice, not an independent speaker.
- Speed variants remain unavailable: current FFmpeg regenerates a different hash for one file, and frozen hashes are not changed. Clean/noise regeneration verified 2,112 files against the existing hashes. The ASR subset deliberately uses existing hash-verified clean WAVs.
- Existing helper test numbers are not an untouched held-out test: earlier code and notes reveal that some helper question text had already been inspected. Report them as exploratory, and treat clean helper evaluation as future work.
- Guard: make eval-test logs access only after checking committed hypotheses, then integration.heldout prepares outputs and m7 recomputes the report. No rule, threshold or model selection is changed after results are seen. Negative results are retained.
