# Experiment 1 — smoke

Population frozen at 80 of 328 synthetic development conversations, 12 families, 160 clips.
This smoke stage expected 4 recordings per model. Completed 12 predictions; 0 failed or missing.
All-model paired comparison includes 2 conversations with both audio conditions complete.

Original-script and pronunciation-prepared TTS-input scores are reported independently. TTS input is joined in indexed turn order; neither reference has native-speaker validation.
Pooled WER/CER use summed edit counts and reference lengths. Mean WER/CER weight recordings equally.
Primary WER retains punctuation; punctuation-stripped WER is secondary. CER counts Unicode code points, including spaces/punctuation after comparison normalization.
Medicine precision/recall and exact-recording accuracy use the existing longest-token alias matcher, with mention counts preserved.
Negation accuracy is exact equality of detected cue multisets, alongside cue precision/recall; semantic scope and cross-turn interpretation require separate assessment.
Number and unit scores use the existing vocabulary matcher. Dose/unit literal accuracy measures reproduction of explicit field spans, or literal labelled values that also occur as complete tokens in the original reference. It excludes unsupported textual realizations, does not associate values with the correct medicine, and reports support counts. Empty denominators are blank/null.
RTF is elapsed transcription/scoring-independent wall time divided by audio duration. Model loading is recorded separately; first-call initialization remains in the first recording's latency. Batch size is one; workers execute sequentially.
Pairwise differences are second model minus first, using mean recording error per conversation. Both variants stay grouped. Bootstrap intervals resample conversations (2,000 draws, fixed seed); intervals from smoke samples are descriptive.
No fine tuning or medicine vocabulary bias is applied. Optional model qualification is recorded at experiment root. The complete benchmark requires explicit integration review.

See metrics_by_model.csv, medicine_metrics.csv, clean_vs_noisy.csv, per_conversation_results.csv, failed_recordings.csv, reference_condition_differences.csv, paired_comparisons.json, and comparison.png. Raw transcript objects and settings are in predictions.jsonl; checkpoint hashes and configurations are retained in each model directory.
