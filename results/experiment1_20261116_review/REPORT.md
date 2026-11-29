# Experiment 1 integration review

Implementation and smoke validation are complete. The 160-clip benchmark is awaiting review.

The frozen manifest contains exactly 80 development conversations, 12 template families and 160 recordings. Each conversation has one mms_kan_base clean recording and one white_snr10 recording. All original audio and reference hashes were verified. The other 248 development scripts and the public-real audio collection are excluded.

The smoke sample was chosen explicitly as m1-b3-000 and m1-e5-008, covering medicine names, negation and a labelled dose/unit example. Both clean and noisy variants were run sequentially for each of the three existing adapters, with batch size one and vocabulary bias disabled. All 12 predictions completed with nonempty schema-valid transcripts. This sample checks integration and is too small for a model ranking.

| Model | Audio | Clips | Original WER | Original CER | TTS-input WER | TTS-input CER | RTF |
|---|---|---:|---:|---:|---:|---:|---:|
| vaani_whisper_small | clean | 2 | 60.71% | 16.75% | 60.71% | 14.81% | 0.975 |
| vaani_whisper_small | white_snr10 | 2 | 107.14% | 38.76% | 107.14% | 36.57% | 1.377 |
| indicconformer_ctc_int8 | clean | 2 | 67.86% | 18.18% | 64.29% | 13.43% | 0.220 |
| indicconformer_ctc_int8 | white_snr10 | 2 | 71.43% | 18.66% | 71.43% | 19.44% | 0.171 |
| vaani_fastconformer_tdt_int8 | clean | 2 | 53.57% | 17.70% | 53.57% | 13.43% | 0.066 |
| vaani_fastconformer_tdt_int8 | white_snr10 | 2 | 57.14% | 19.14% | 57.14% | 17.59% | 0.071 |

WER can exceed 100% when insertions make the edit count exceed the number of reference words. RTF includes transcription wall time and excludes model loading and metric calculation. Cold first-call work remains in the first clip. Resource contention and thermal conditions were uncontrolled during this integration check.

| Model | Audio | Medicine hits | Missing | Extra |
|---|---|---:|---:|---:|
| vaani_whisper_small | clean | 0/4 | 4 | 0 |
| vaani_whisper_small | white_snr10 | 0/4 | 4 | 0 |
| indicconformer_ctc_int8 | clean | 0/4 | 4 | 0 |
| indicconformer_ctc_int8 | white_snr10 | 0/4 | 4 | 0 |
| vaani_fastconformer_tdt_int8 | clean | 0/4 | 4 | 0 |
| vaani_fastconformer_tdt_int8 | white_snr10 | 0/4 | 4 | 0 |

The model configuration and file hashes preserve the audited integrations. IndicConformer uses the Docglasses-AI community INT8 export of the multilingual 600M checkpoint with its Kannada token mask and greedy CTC decoder. Vaani FastConformer uses the OpenVoiceOS community INT8 encoder and decoder/joint graphs through the existing ONNX-ASR TDT implementation. Vaani Whisper Small uses the existing local CT2 conversion, beam size three, two CPU threads, word timestamps, non-speech rejection and no VAD trimming.

Optional candidate assessments are in optional_qualification.json and qualification_environment.json. SraVaani lacks a local checkpoint and adapter, and the official primary repository requires acceptance of access conditions. Its published ONNX route has not been validated here. Whisper Large-v3 Q5_0 lacks a local checkpoint and qualified whisper.cpp binary. The environment probes also found no cmake on PATH and xcrun could not locate a Metal compiler. Neither optional model has passed inference or Metal validation. Their setup and isolated smoke tests require a subsequent integration step. They are excluded from the current runner model set.

The runner exposes the three demonstrated models only. A future optional adapter must be explicitly integrated, qualified and compared using its exact checkpoint and decoding configuration before adding it to MODEL_IDS. This limitation is intentional and visible in the qualification files.

Negation accuracy means exact equality of recognized negation cue counts. Cue precision and recall are also included. Semantic negation scope, speaker attribution and cross-turn relationships are outside this ASR metric. Dose/unit accuracy measures literal recovery of supported annotated spans or labelled values that occur as complete tokens in the original script. The smoke sample supports one such dose and unit per condition. The report gives the support denominator. This check cannot establish that a recognized number belongs to the correct medicine.

Original script and indexed pronunciation-prepared TTS input remain separate references throughout. Both use the existing comparison normalizer. Punctuation is retained in primary WER/CER and removed for secondary WER. Medicine scoring uses existing aliases and count-aware exact matching. Predicted repetitions contribute extra mentions. Undefined precision, recall and unsupported field accuracy remain null or blank.

Pairwise comparisons use only conversations with both conditions completed for every model. They report differences in mean recording error per conversation, with second model minus first. The 2,000-draw bootstrap resamples conversations and groups both variants together. Smoke confidence intervals are descriptive. A complete run will also report failed and missing predictions, with expected and completed counts beside every metric.

Validation passed 13 regression tests and Ruff checks. Tests cover missing/duplicate pairs, split and voice errors, corrupted audio hashes, count-aware medicine scoring, literal token boundaries, separate reference conditions, supported dose/unit checks, common completed pairs, failure coverage, exclusive output creation and blocking the full run without review. The chart was visually checked.

Generated files are under smoke/summary. They include predictions.jsonl, metrics_by_model.csv, clean_vs_noisy.csv, medicine_metrics.csv, per_conversation_results.csv, failed_recordings.csv, reference_condition_differences.csv, paired_comparisons.json, comparison.png and REPORT.md. Each model directory retains checkpoint.json, configuration.json, predictions.jsonl and the executed runner/scorer source snapshot.

The initial smoke pass is preserved separately in results/experiment1_20261116. The review directory contains the final run after tightening dose/unit support rules. Existing historical evaluations and dataset files were preserved.

From the repository root, inspect this review directory and integration/experiment1.py. The later full-run command is `.venv/bin/python -B -m integration.experiment1 full --review-approved`. The explicit review flag, passed smoke statuses, frozen input identity, and unchanged model/dependency/source metadata are checked before launching. The command has not been executed with approval. Output creation is exclusive. Existing results cause a refusal, so retries require a new experiment directory.
