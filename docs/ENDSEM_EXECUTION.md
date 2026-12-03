# End-sem execution

24 November 2026. We are continuing in successive experiments, with free local resources. The three-model development benchmark remains the starting evidence.

## The contribution the group will demonstrate

The group can demonstrate its own work through audio judgements, annotated disagreements, controlled comparisons and observed use of the review workflow. Record who did each activity and link the resulting evidence. Software-generated test results and model predictions should retain their automated provenance.

| Group responsibility | Concrete work | Evidence to retain |
|---|---|---|
| Study coordination | Define a question, freeze the comparison and record why the setting was chosen | Dated experiment specification and decisions |
| Kannada listening review | Transcribe the audio before seeing the expected script or model output | Independent reviewer A sheet |
| Independent second review | Repeat listening independently and identify unclear words | Reviewer B sheet and disagreement list |
| Adjudication and error analysis | Replay disputed words, distinguish TTS pronunciation errors, ASR errors and dictionary misses | Adjudication sheet with reasons and unresolved cases |
| Prototype workflow | Test upload, edit, replay, re-verification and physician approval with volunteers | Observations, timing and issues found |
| Quantitative evaluation | Check denominators and reproduce paired comparisons and failure counts | Reproducible results and an explanation of each metric |
| Validation and presentation | Verify role access and counsel-card wording, assemble examples of decisions changed by evidence | Access test results, reviewed cards and demonstration |

Assign these activities according to each member's skills. A fluent Kannada listener can be a recruited volunteer. Kannada transcription and clinical content review require the relevant language or clinical expertise. Review medical statements with an appropriately qualified reviewer. Keep volunteer identities and consent records separate from coded results. The existing E7 study protocol in `m7_eval/e7_kit/protocol.md` provides consent, counterbalancing and observation sheets for testing review behaviour with made-up cases.

## First human task

The new packet is at `results/endsem_20261124/listening-review/participant/`. It contains 12 clean synthetic WAVs, one per development template family, selected with a fixed seed before listening outcomes, plus two blank review sheets. Give each listener only that participant directory. The facilitator keeps `facilitator-key.json` outside the participant packet.

1. Each listener writes exactly what they hear before seeing any script, model output or another listener's answer.
2. They mark uncertain spans and record medicine names, negation and its target, dose and unit as heard. They record elapsed review time.
3. The adjudicator replays disagreements and records an agreed transcript or an unresolved span in `adjudication.csv`.
4. Only then compare the adjudicated text with the original script and the saved ASR predictions. Record whether an error came from pronunciation, recognition, alias matching or downstream extraction.

One volunteer can complete reviewer A first. Keep reviewer B and adjudication pending until the relevant independent reviewer is available.

The packet audits existing synthetic audio. Recordings from independent human speakers are a separate dataset to collect later. No completed human reviews are claimed by preparing the packet.

## Main application model selection

The live upload pipeline accepts a pinned recognizer selected through two local settings. It still uses the authenticated patient API, evidence-linked extraction and physician review path.

```
MAATUMITRA_ASR_MODEL=indicconformer-kannada-int8
MAATUMITRA_ASR_MODEL_DIR=/absolute/path/to/runtime/models/indicconformer-kannada-int8
```

The local `.env` now selects IndicConformer CTC INT8 using its existing checkpoint. Restarting `python -m integration.launch` loads that setting. When port 8000 is occupied, use `python -m integration.launch --api-port 18000 --ui-port 18501`. Other supported names are `whisper-small-vaani-kannada`, `vaani-fastconformer-kannada-int8` and `whisper-kannada-medium-ct2`, each with its matching directory. An existing configuration containing only a Whisper model directory retains its previous behaviour. Invalid model names and known checkpoint hash mismatches fail before creating a draft encounter.

IndicConformer had the lowest pooled word and character error in the completed 80-conversation benchmark. Medicine recall is still poor. Its adapter supplies exact text evidence with null word times, so review uses the full recording. Whisper Small supplies word timestamps. The API and PostgreSQL workflow test exercises all three demonstrated adapters, including access denial, draft creation, protected audio, review and a simulated physician approval.

## Larger-model qualification

The next candidate is the published Whisper Large-v3 Q5_0 checkpoint in whisper.cpp. Its approximately 1.08 GB file is downloaded once and SHA-256 verified. The isolated CPU build uses Apple Accelerate, two threads and beam size three. It uses the existing four smoke recordings, original-script and prepared-TTS references, and the frozen medicine scorer. Vocabulary prompts remain disabled for this comparison.

The runner is `integration/qualify_whisper_cpp.py`. It writes to an explicitly new output directory. It retains the raw CLI JSON, transcripts, commands, exit status, stderr, resource measurements, both reference scores and a comparison with the existing models on the same recordings. Each CLI invocation reloads the model, so its process wall time includes loading. Baseline adapter latency excludes model loading. Interpret these timing scopes separately.

A passed smoke test establishes basic execution and scoring. The 160-recording benchmark is the subsequent comparison. The previously inspected original test split remains excluded. Model qualification and synthetic results do not establish human Kannada or clinical accuracy.

## Evidence that will determine the following change

Measure pooled and per-recording WER and CER, medicine recall and precision, missing and extra mentions, negation cues, supported dose/unit literals, runtime and completion counts. For larger comparisons, keep clean/noisy versions grouped by conversation. For the later vocabulary experiment, compare the same decoder with and without a fixed list, and retain both recovered names and false insertions.

Keep the exact-alias score for continuity. Use the independent listening review to investigate near-spellings and semantic errors, and report human adjudication alongside the automatic score. Any alias or extraction change needs its own version and a fresh evaluation. Collect a future speaker-disjoint confirmation set before claiming gains beyond development data.
