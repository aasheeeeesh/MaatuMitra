# MaatuMitra Experiment 1 — three-model development benchmark

Completed 480 ASR predictions. Recording failures: 0. Missing predictions: 0. Startup failures: 0.

The frozen population contains 80 of 328 development conversations, all 12 development template families, and 160 original synthetic WAV recordings. Each conversation contributes one clean and one white-noise 10 dB recording from the same MMS Kannada base voice. Original test audio and the 250 public-real WAVs are outside this experiment.

The complete regression suite passed 1,537 tests with PostgreSQL reachable before this run. The updated four-clip smoke sample passed for each model. Existing checkpoints and decoders were preserved, vocabulary prompts were disabled, and model workers ran sequentially with batch size one.

## Corpus-pooled results

| Model | Audio | Reference | Clips | WER | CER | Mean recording WER | Mean recording CER | Punctuation-stripped WER |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Vaani Whisper Small | clean | original | 80 | 73.78% | 35.11% | 74.03% | 32.48% | 61.45% |
| Vaani Whisper Small | clean | tts | 80 | 73.32% | 28.77% | 73.66% | 26.88% | 60.73% |
| Vaani Whisper Small | white_snr10 | original | 80 | 98.01% | 48.74% | 108.12% | 51.45% | 85.19% |
| Vaani Whisper Small | white_snr10 | tts | 80 | 97.32% | 42.48% | 107.53% | 46.35% | 84.29% |
| IndicConformer INT8 CTC | clean | original | 80 | 50.92% | 20.60% | 53.61% | 20.00% | 38.25% |
| IndicConformer INT8 CTC | clean | tts | 80 | 49.69% | 14.40% | 52.64% | 14.73% | 36.93% |
| IndicConformer INT8 CTC | white_snr10 | original | 80 | 49.24% | 20.47% | 51.74% | 19.88% | 35.53% |
| IndicConformer INT8 CTC | white_snr10 | tts | 80 | 48.39% | 15.66% | 51.04% | 15.75% | 34.59% |
| Vaani FastConformer INT8 TDT | clean | original | 80 | 51.83% | 23.49% | 54.45% | 22.26% | 39.15% |
| Vaani FastConformer INT8 TDT | clean | tts | 80 | 50.76% | 18.11% | 53.58% | 17.62% | 37.92% |
| Vaani FastConformer INT8 TDT | white_snr10 | original | 80 | 49.85% | 21.34% | 53.21% | 20.71% | 35.90% |
| Vaani FastConformer INT8 TDT | white_snr10 | tts | 80 | 49.16% | 15.73% | 52.63% | 15.98% | 35.05% |

Pooled errors sum edit counts before dividing by total reference length. Mean recording errors weight recordings equally. Primary WER uses whitespace tokens with punctuation retained. CER counts Unicode code points, including spaces and punctuation after the frozen comparison normalization. Rates can exceed 100% when insertions exceed the reference length.

Original-script and indexed pronunciation-prepared TTS-input scores remain separate. The TTS input is a recorded synthesis instruction, and acoustic fidelity to that instruction has not been independently validated. Reference-condition differences therefore measure sensitivity to reference wording and transcription preparation. They cannot isolate human-speech recognition accuracy.

## Strict medicine matching

| Model | Audio | Reference | Matched/reference mentions | Precision | Recall | Missing | Extra | Exact recording accuracy |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Vaani Whisper Small | clean | original | 6/104 | 100.00% | 5.77% | 98 | 0 | 23.75% |
| Vaani Whisper Small | clean | tts | 6/103 | 100.00% | 5.83% | 97 | 0 | 23.75% |
| Vaani Whisper Small | white_snr10 | original | 4/104 | 100.00% | 3.85% | 100 | 0 | 20.00% |
| Vaani Whisper Small | white_snr10 | tts | 4/103 | 100.00% | 3.88% | 99 | 0 | 20.00% |
| IndicConformer INT8 CTC | clean | original | 7/104 | 87.50% | 6.73% | 97 | 1 | 26.25% |
| IndicConformer INT8 CTC | clean | tts | 7/103 | 87.50% | 6.80% | 96 | 1 | 26.25% |
| IndicConformer INT8 CTC | white_snr10 | original | 6/104 | 100.00% | 5.77% | 98 | 0 | 25.00% |
| IndicConformer INT8 CTC | white_snr10 | tts | 6/103 | 100.00% | 5.83% | 97 | 0 | 25.00% |
| Vaani FastConformer INT8 TDT | clean | original | 6/104 | 100.00% | 5.77% | 98 | 0 | 22.50% |
| Vaani FastConformer INT8 TDT | clean | tts | 6/103 | 100.00% | 5.83% | 97 | 0 | 22.50% |
| Vaani FastConformer INT8 TDT | white_snr10 | original | 6/104 | 100.00% | 5.77% | 98 | 0 | 22.50% |
| Vaani FastConformer INT8 TDT | white_snr10 | tts | 6/103 | 100.00% | 5.83% | 97 | 0 | 22.50% |

The 34-medicine dictionary and exact token-alias matcher were frozen. Mentions in questions and negated statements count as spoken medicine mentions. Repeated mentions are counted separately. A wrong medicine contributes one missing and one extra mention. Precision is undefined when no dictionary-recognized medicine is predicted.

The smoke investigation established that dental/retroflex substitutions, vowel changes and split words can prevent exact matches even when a drug-like expression is present. The strict scores retain those failures. Extra-mention counts detect insertions recognized by the dictionary. Medicine-like expressions outside accepted aliases require separate adjudication.

## Negation and supported dose/unit checks

| Model | Audio | Negation cue exact recording accuracy | Negation cue recall | Supported dose literal hits/labels | Supported unit literal hits/labels |
|---|---|---:|---:|---:|---:|
| Vaani Whisper Small | clean | 72.50% | 36.36% | 0/31 | 0/32 |
| Vaani Whisper Small | white_snr10 | 80.00% | 56.82% | 0/31 | 0/32 |
| IndicConformer INT8 CTC | clean | 82.50% | 61.36% | 0/31 | 0/32 |
| IndicConformer INT8 CTC | white_snr10 | 80.00% | 59.09% | 0/31 | 0/32 |
| Vaani FastConformer INT8 TDT | clean | 81.25% | 61.36% | 0/31 | 0/32 |
| Vaani FastConformer INT8 TDT | white_snr10 | 77.50% | 52.27% | 0/31 | 0/32 |

Negation accuracy measures equality of detected negation-cue multisets. It does not measure semantic scope or cross-turn interpretation. Dose/unit literal checks use explicit annotated spans, or labelled values that also occur as complete tokens in the original script. They report support denominators and cannot establish association with the correct medicine. Unit spelling differences introduced by TTS preparation can affect literal results. These are transcription diagnostics.

## Clean/noisy paired differences

| Model | Reference | Metric | Conversations | Mean noisy-minus-clean difference, percentage points | 95% bootstrap interval, percentage points |
|---|---|---|---:|---:|---:|
| Vaani Whisper Small | original | wer | 80 | 34.09 | [19.33, 50.14] |
| Vaani Whisper Small | original | cer | 80 | 18.97 | [9.91, 29.00] |
| Vaani Whisper Small | tts | wer | 80 | 33.87 | [19.10, 49.95] |
| Vaani Whisper Small | tts | cer | 80 | 19.48 | [10.58, 29.32] |
| IndicConformer INT8 CTC | original | wer | 80 | -1.87 | [-3.36, -0.40] |
| IndicConformer INT8 CTC | original | cer | 80 | -0.12 | [-0.85, 0.73] |
| IndicConformer INT8 CTC | tts | wer | 80 | -1.60 | [-3.09, -0.12] |
| IndicConformer INT8 CTC | tts | cer | 80 | 1.02 | [0.14, 1.93] |
| Vaani FastConformer INT8 TDT | original | wer | 80 | -1.25 | [-3.83, 1.30] |
| Vaani FastConformer INT8 TDT | original | cer | 80 | -1.55 | [-3.41, 0.08] |
| Vaani FastConformer INT8 TDT | tts | wer | 80 | -0.95 | [-3.68, 1.69] |
| Vaani FastConformer INT8 TDT | tts | cer | 80 | -1.64 | [-3.78, 0.22] |

## Paired model comparisons against the original script

| First model | Second model | Audio | Metric | Conversations | Mean second-minus-first difference, percentage points | 95% bootstrap interval, percentage points |
|---|---|---|---|---:|---:|---:|
| Vaani Whisper Small | IndicConformer INT8 CTC | clean | wer | 80 | -20.42 | [-28.29, -12.71] |
| Vaani Whisper Small | IndicConformer INT8 CTC | white_snr10 | wer | 80 | -56.38 | [-71.56, -42.17] |
| Vaani Whisper Small | Vaani FastConformer INT8 TDT | clean | wer | 80 | -19.58 | [-27.91, -11.69] |
| Vaani Whisper Small | Vaani FastConformer INT8 TDT | white_snr10 | wer | 80 | -54.92 | [-69.13, -41.69] |
| IndicConformer INT8 CTC | Vaani FastConformer INT8 TDT | clean | wer | 80 | 0.84 | [-1.71, 3.40] |
| IndicConformer INT8 CTC | Vaani FastConformer INT8 TDT | white_snr10 | wer | 80 | 1.46 | [-1.27, 4.21] |
| Vaani Whisper Small | IndicConformer INT8 CTC | clean | cer | 80 | -12.48 | [-16.92, -8.16] |
| Vaani Whisper Small | IndicConformer INT8 CTC | white_snr10 | cer | 80 | -31.57 | [-40.32, -23.84] |
| Vaani Whisper Small | Vaani FastConformer INT8 TDT | clean | cer | 80 | -10.21 | [-14.72, -5.67] |
| Vaani Whisper Small | Vaani FastConformer INT8 TDT | white_snr10 | cer | 80 | -30.74 | [-39.21, -23.12] |
| IndicConformer INT8 CTC | Vaani FastConformer INT8 TDT | clean | cer | 80 | 2.26 | [0.93, 3.85] |
| IndicConformer INT8 CTC | Vaani FastConformer INT8 TDT | white_snr10 | cer | 80 | 0.83 | [-0.20, 1.77] |

Paired comparisons use 80 conversations with both audio conditions completed for every model. The estimand is the mean recording-rate difference per conversation. The fixed-seed bootstrap uses 2,000 conversation resamples and keeps clean/noisy recordings grouped. These intervals describe this synthetic development population. They do not establish performance on a fresh clinical or human-speaker test set.

## Runtime and coverage

| Model | Expected | Completed | Failed recordings | Missing predictions | Startup failures | Exit code | Median latency, seconds | Median RTF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Vaani Whisper Small | 160 | 160 | 0 | 0 | 0 | 0 | 14.660 | 0.970 |
| IndicConformer INT8 CTC | 160 | 160 | 0 | 0 | 0 | 0 | 1.830 | 0.125 |
| Vaani FastConformer INT8 TDT | 160 | 160 | 0 | 0 | 0 | 0 | 0.782 | 0.052 |

Latency measures wall time around each adapter transcription call, including its audio decoding and speech guard. It excludes model loading and metric calculation. First-call initialization remains in the first recording. The parent loads one model per process and records model load time separately. Thread count is two for each adapter. Timing is specific to the local M1 environment and workload.

For each model, expected = completed + failed recordings + missing predictions. Startup failures count process events and may also cause missing predictions. Explicit recording exceptions, startup exceptions, process exits after startup and absent predictions are retained separately. Per-model stdout/stderr and process metadata are under full/execution/.

## Reproducibility and limitations

- The frozen input manifest records conversation, family, voice, exact variant, input paths, SHA-256 hashes, duration and both reference forms.
- Each model directory retains checkpoint/source hashes, package versions, decoding configuration and its executed runner/scorer snapshots.
- IndicConformer uses the community-exported multilingual 600M INT8 CTC model with a Kannada token mask. FastConformer uses the community INT8 ONNX TDT export. Results identify these precise integrations.
- The corpus has a single synthetic TTS voice and template-generated conversations. Native-speaker and clinical validation remain future work.
- These are development results from an already inspected corpus. The original test split was excluded from model selection and inference in this experiment.
- Whisper Large-v3 and SraVaani are outside this model set.

The primary chart is comparison.png. The supplementary chart is reference_condition_comparison.png. Full numeric evidence is in metrics_by_model.csv, medicine_metrics.csv, per_conversation_results.csv, clean_vs_noisy.csv, paired_comparisons.json and reference_condition_differences.csv. Coverage and exceptions are in coverage_by_model.csv, failed_recordings.csv, missing_predictions.csv and startup_failures.csv. Raw transcript objects and settings are in predictions.jsonl.

## Observed scoring caveats

The original-reference medicine denominator is 104 mentions per audio condition. The TTS-input denominator is 103. The difference is conversation m1-e7-015. Original `oral rehydration salts` is a recognized ORS alias, while indexed TTS `ಓರಲ್ ರಿಹೈಡ್ರೇಷನ್ ಸಾಲ್ಟ್ಸ್` is absent from the frozen alias inventory. Zinc is recognized in both. The denominator difference is an alias-coverage issue and should be considered when comparing medicine recall across reference conditions. The original-script endpoint and all stored scores are preserved.

The single extra exact medicine mention occurs in clean IndicConformer output for m1-c3-007, where the output contains `ಅಮಾಕ್ಸಿ`, a recognized amoxicillin alias. The frozen scorer counts it as an extra identity relative to the original reference.

All models score 0/31 on supported dose literals and 0/32 on supported unit literals in each condition. These metrics require the reference's literal value or span. Kannada number-word and unit renderings can fail those checks. The result cannot establish that no spoken dose or unit information was recovered. Number/unit cue scores and raw transcripts should be inspected alongside these literal diagnostics.
