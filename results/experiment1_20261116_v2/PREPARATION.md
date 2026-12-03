# Experiment 1 version 2 preparation report

The three-model benchmark is prepared and validated. The current stage contains fresh smoke results and validation evidence. Full inference awaits the launch command below.

The frozen population is 80 development conversations, all 12 development template families, and 160 original WAV recordings. Each conversation has one mms_kan_base clean recording and one white_snr10 recording. The entire manifest is identical to the previously reviewed manifest. Original audio, reference, structured-label, split, lexicon and scorer-configuration hashes all revalidated.

The complete regression suite passed with PostgreSQL reachable, including access-control, database and live integration tests. Final result was **1,537 passed, zero failures, zero errors, zero skipped**. The 16 Experiment 1 regression cases include startup exceptions, parent stderr/exit-code capture, late worker failure, explicit failed recordings, missing predictions and the coverage equation. The earlier network-restricted run is retained as a separate log and XML report. Ruff checks and formatting checks passed on the changed files.

Fresh smoke validation ran two fixed conversations under both conditions through each model sequentially. All **12 of 12 predictions completed**, all three processes exited zero, and startup-failure, recording-failure and missing-prediction counts were all zero. Both original-script and TTS-input scores exist for every prediction. Vocabulary hints were disabled. Each model's current checkpoint, dependency and source metadata matches its fresh smoke snapshot.

## Reporting changes

A startup-ready marker distinguishes initialization from recording processing. Startup exceptions persist their full traceback. Every worker launch records stdout.log, stderr.log, exit code, command, elapsed time, startup status and stderr content under the phase's execution directory. Even import/setup failures before the model directory exists remain visible in parent-captured stderr and process.json.

The summary separates startup_failures, failed_recordings, missing_predictions and worker_failures_after_startup. The last category distinguishes abnormal exits after successful startup. Coverage is saved per model with expected, completed, failed, missing and exit-code fields. For each model, expected = completed + failed_recordings + missing_predictions. A startup failure is a process event and can also cause missing predictions.

Failed recording rows retain their exception and traceback. Missing prediction rows retain an explicit reason. The summary predictions.jsonl retains both completed and failed prediction records. Missing recordings are represented in missing_predictions.csv. A failed model does not erase successful results from another model.

## Model set and endpoints

The set is exactly Vaani Whisper Small through its existing CT2 conversion, IndicConformer through the existing Kannada-masked community INT8 CTC export, and Vaani FastConformer through the existing community INT8 TDT integration. Processes run sequentially, one recording at a time. The optional models are explicitly excluded in experiment_config.json.

The original Kannada script and indexed pronunciation-prepared TTS input remain separate reference conditions. The strict 34-medicine dictionary, aliases, matching implementation and normalization remain frozen. Outputs include pooled and mean recording WER/CER, secondary punctuation-stripped WER, per-recording WER/CER, medicine exact matches/precision/recall/missing/extra counts, negation cue accuracy, supported dose/unit literal accuracy, latency and real-time factor. Negation cue accuracy does not assess clinical negation scope. Dose/unit literal accuracy reports supporting denominators and cannot establish medicine-to-dose association. Undefined ratios remain blank/null.

Clean/noisy and inter-model comparisons use common completed conversation pairs, keeping both variants grouped during the conversation bootstrap. Failures and expected/completed coverage remain visible alongside metrics.

## Launch command

Run from `/Users/vipulkhokhar/Documents/Codex/2026-11-14/maatumitra-your-kannada-speech-friend-for/work/MaatuMitra`.

```sh
.venv/bin/python -B -m integration.experiment1 full --out results/experiment1_20261116_v2 --review-approved
```

The command revalidates the frozen manifest, checks the exact three-model configuration and passed fresh smoke results, and verifies checkpoint/dependency/source metadata. It then records explicit launch approval and starts three blocking worker subprocesses in the displayed model order. Each attempts 160 clips, yielding **480 expected predictions** with two scored references per completed prediction. It scores the same decoded text against the two references, so the references do not double the number of ASR calls.

Each worker loads only its own existing checkpoint. Vocabulary prompts remain disabled. After all workers finish, the command writes the full-stage CSVs, charts, paired comparisons and Markdown research report under `full/summary/`. Per-model transcripts/configuration/checkpoint metadata are under `full/<model>/`, and process logs are under `full/execution/<model>/`. Worker stdout logs show recording-level progress while the command is running.

Output creation is exclusive. An existing phase directory causes refusal. A partial execution must be retained and a new version prepared for a retry. There is no automatic resume in this version. The command performs the three-model experiment specified here.

## Available smoke outputs

`smoke/summary/` contains predictions.jsonl, metrics_by_model.csv, medicine_metrics.csv, per_conversation_results.csv, clean_vs_noisy.csv, failed_recordings.csv, missing_predictions.csv, startup_failures.csv, coverage_by_model.csv, reference_condition_differences.csv, paired_comparisons.json, status.json, comparison.png and REPORT.md.

`validation/preflight.json` records machine-readable preparation checks. `validation/regression_with_postgres.xml` and `validation_regression_with_postgres.log` contain the complete regression results. All 10,031 previously recorded protected files retained their original hashes, including dataset files, historical results and clinical/database/UI source files. The full stage and launch-approval file are absent at this preparation checkpoint.
