# Experiment 1 — full

Population frozen at 80 of 328 synthetic development conversations, 12 families, 160 clips.
This full stage expected 160 recordings per model. Completed 480 predictions, 0 recording failures, 0 missing predictions and 0 startup failures.
For every model, expected = completed + failed_recordings + missing_predictions. Startup failures count worker launches and can also cause missing predictions.
Worker stdout/stderr, exit codes and startup tracebacks are persisted under execution/.
All-model paired comparison includes 80 conversations with both audio conditions complete.

Original-script and pronunciation-prepared TTS-input scores are reported independently. TTS input is joined in indexed turn order; neither reference has native-speaker validation.
Pooled WER/CER use summed edit counts and reference lengths. Mean WER/CER weight recordings equally.
Primary WER retains punctuation; punctuation-stripped WER is secondary. CER counts Unicode code points, including spaces/punctuation after comparison normalization.
Medicine precision/recall and exact-recording accuracy use the existing longest-token alias matcher, with mention counts preserved.
Negation accuracy is exact equality of detected cue multisets, alongside cue precision/recall; semantic scope and cross-turn interpretation require separate assessment.
Number and unit scores use the existing vocabulary matcher. Dose/unit literal accuracy measures reproduction of explicit field spans, or literal labelled values that also occur as complete tokens in the original reference. It excludes unsupported textual realizations, does not associate values with the correct medicine, and reports support counts. Empty denominators are blank/null.
RTF is elapsed transcription/scoring-independent wall time divided by audio duration. Model loading is recorded separately; first-call initialization remains in the first recording's latency. Batch size is one; workers execute sequentially.
Pairwise differences are second model minus first, using mean recording error per conversation. Both variants stay grouped. Bootstrap intervals resample conversations (2,000 draws, fixed seed); intervals from smoke samples are descriptive.
No fine tuning or medicine vocabulary bias is applied. The experiment model set contains exactly the three demonstrated adapters. Large-v3 and SraVaani are excluded from this version. The complete benchmark requires explicit integration review.

See metrics_by_model.csv, medicine_metrics.csv, clean_vs_noisy.csv, per_conversation_results.csv, failed_recordings.csv, missing_predictions.csv, startup_failures.csv, coverage_by_model.csv, reference_condition_differences.csv, paired_comparisons.json, and comparison.png. Raw transcript objects and settings are in predictions.jsonl; checkpoint hashes and configurations are retained in each model directory.

## Results

| Model | Audio | Reference | Completed/expected | Pooled WER | Pooled CER | Mean WER | Mean CER | RTF |
|---|---|---|---|---|---|---|---|---|
| vaani_whisper_small | clean | original | 80/80 | 0.7378 | 0.3511 | 0.7403 | 0.3248 | 1.0038 |
| vaani_whisper_small | clean | tts | 80/80 | 0.7332 | 0.2877 | 0.7366 | 0.2688 | 1.0038 |
| vaani_whisper_small | white_snr10 | original | 80/80 | 0.9801 | 0.4874 | 1.0812 | 0.5145 | 1.2165 |
| vaani_whisper_small | white_snr10 | tts | 80/80 | 0.9732 | 0.4248 | 1.0753 | 0.4635 | 1.2165 |
| indicconformer_ctc_int8 | clean | original | 80/80 | 0.5092 | 0.2060 | 0.5361 | 0.2000 | 0.1382 |
| indicconformer_ctc_int8 | clean | tts | 80/80 | 0.4969 | 0.1440 | 0.5264 | 0.1473 | 0.1382 |
| indicconformer_ctc_int8 | white_snr10 | original | 80/80 | 0.4924 | 0.2047 | 0.5174 | 0.1988 | 0.1329 |
| indicconformer_ctc_int8 | white_snr10 | tts | 80/80 | 0.4839 | 0.1566 | 0.5104 | 0.1575 | 0.1329 |
| vaani_fastconformer_tdt_int8 | clean | original | 80/80 | 0.5183 | 0.2349 | 0.5445 | 0.2226 | 0.0614 |
| vaani_fastconformer_tdt_int8 | clean | tts | 80/80 | 0.5076 | 0.1811 | 0.5358 | 0.1762 | 0.0614 |
| vaani_fastconformer_tdt_int8 | white_snr10 | original | 80/80 | 0.4985 | 0.2134 | 0.5321 | 0.2071 | 0.0615 |
| vaani_fastconformer_tdt_int8 | white_snr10 | tts | 80/80 | 0.4916 | 0.1573 | 0.5263 | 0.1598 | 0.0615 |

## Coverage

| Model | Expected | Completed | Recording failures | Missing | Startup failures | Exit code |
|---|---|---|---|---|---|---|
| vaani_whisper_small | 160 | 160 | 0 | 0 | 0 | 0 |
| indicconformer_ctc_int8 | 160 | 160 | 0 | 0 | 0 | 0 |
| vaani_fastconformer_tdt_int8 | 160 | 160 | 0 | 0 | 0 | 0 |
