# Experiment 1 — smoke

Population frozen at 80 of 328 synthetic development conversations, 12 families, 160 clips.
This smoke stage expected 4 recordings per model. Completed 12 predictions, 0 recording failures, 0 missing predictions and 0 startup failures.
For every model, expected = completed + failed_recordings + missing_predictions. Startup failures count worker launches and can also cause missing predictions.
Worker stdout/stderr, exit codes and startup tracebacks are persisted under execution/.
All-model paired comparison includes 2 conversations with both audio conditions complete.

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
| vaani_whisper_small | clean | original | 2/2 | 0.6071 | 0.1675 | 0.6500 | 0.1600 | 0.8120 |
| vaani_whisper_small | clean | tts | 2/2 | 0.6071 | 0.1481 | 0.6500 | 0.1460 | 0.8120 |
| vaani_whisper_small | white_snr10 | original | 2/2 | 1.0714 | 0.3876 | 1.0875 | 0.3404 | 1.1111 |
| vaani_whisper_small | white_snr10 | tts | 2/2 | 1.0714 | 0.3657 | 1.0875 | 0.3232 | 1.1111 |
| indicconformer_ctc_int8 | clean | original | 2/2 | 0.6786 | 0.1818 | 0.7750 | 0.1747 | 0.1903 |
| indicconformer_ctc_int8 | clean | tts | 2/2 | 0.6429 | 0.1343 | 0.7500 | 0.1406 | 0.1903 |
| indicconformer_ctc_int8 | white_snr10 | original | 2/2 | 0.7143 | 0.1866 | 0.8000 | 0.1825 | 0.1359 |
| indicconformer_ctc_int8 | white_snr10 | tts | 2/2 | 0.7143 | 0.1944 | 0.8000 | 0.1879 | 0.1359 |
| vaani_fastconformer_tdt_int8 | clean | original | 2/2 | 0.5357 | 0.1770 | 0.6000 | 0.1669 | 0.0816 |
| vaani_fastconformer_tdt_int8 | clean | tts | 2/2 | 0.5357 | 0.1343 | 0.6000 | 0.1361 | 0.0816 |
| vaani_fastconformer_tdt_int8 | white_snr10 | original | 2/2 | 0.5714 | 0.1914 | 0.6250 | 0.1859 | 0.0807 |
| vaani_fastconformer_tdt_int8 | white_snr10 | tts | 2/2 | 0.5714 | 0.1759 | 0.6250 | 0.1748 | 0.0807 |

## Coverage

| Model | Expected | Completed | Recording failures | Missing | Startup failures | Exit code |
|---|---|---|---|---|---|---|
| vaani_whisper_small | 4 | 4 | 0 | 0 | 0 | 0 |
| indicconformer_ctc_int8 | 4 | 4 | 0 | 0 | 0 | 0 |
| vaani_fastconformer_tdt_int8 | 4 | 4 | 0 | 0 | 0 | 0 |
