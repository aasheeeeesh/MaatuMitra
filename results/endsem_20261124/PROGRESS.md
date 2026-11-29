# End-sem execution checkpoint

24 November 2026. This checkpoint adds model choice to the working prototype, measures a larger local candidate, and prepares an independent listening review.

## Working prototype

The main application is configured for `indicconformer-kannada-int8`, using the same community 600M INT8 CTC ONNX checkpoint and Kannada mask as Experiment 1. The API factory validates the selected checkpoint before creating a draft encounter. The previous directory-only Whisper configuration remains supported. Unknown model identifiers and known checkpoint hash mismatches are rejected.

The choice follows the completed 80-conversation benchmark. IndicConformer had 50.92% clean WER and 49.24% noisy WER, versus 73.78% and 98.01% for Vaani Whisper Small. These are the previously published synthetic development results. Medicine recognition remains inadequate for a high-accuracy claim.

The upload, extraction, protected transcript/audio retrieval, review and simulated physician approval workflow passed with Vaani Whisper Small, IndicConformer and Vaani FastConformer against PostgreSQL. Conformer evidence has exact transcript spans and null word times. Its review uses the complete recording.

The launcher now accepts `--api-port` and `--ui-port`. The active demo uses API port 18000 and UI port 18501 because another service answers on port 8000. The real upload check is recorded in `live-demo-check.json`. The uploaded synthetic record remains a draft awaiting human review.

## Large-v3 Q5_0 qualification

The official whisper.cpp model file was downloaded at pinned Hugging Face revision `5359861c739e955e79d9a303bcbc70fb988958b1`. The 1,081,140,203 bytes matched SHA-256 `d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1`. The CPU build uses whisper.cpp commit `d1be6fde11ac6e0407606b4e42fe72d34add8037`, Apple Accelerate, two threads, beam size three, Kannada, temperature zero, disabled fallback and zero carried text context. No contextual vocabulary was provided. CMake is isolated under the project runtime directory.

The first run completed decoding but its macOS resource profiler was denied a system query by the sandbox. It is retained in `large_v3_cpu_smoke/` as an unsuccessful measurement run. The second run used permitted local resource profiling and is retained in `large_v3_cpu_smoke_v2/`.

| Measured run outcome | Result |
|---|---|
| Expected recordings | 4 |
| CLI processes exited successfully | 4 |
| Valid transcripts accepted by the runner | 2 |
| Invalid UTF-8 outputs | 2 |
| Missing predictions | 0 |
| CPU qualification | Failed |
| Metal qualification | Pending |
| Median process wall time across all four | 69.091 seconds |
| Maximum child-process resident memory across all four | 1,903,017,984 bytes, approximately 1.77 GiB |

The longer `m1-e5-008` clean and noisy outputs end with the incomplete byte sequence `e0 b2` inside their transcription string. Strict UTF-8 decoding fails. The raw bytes, valid metadata and process logs are retained. The defect has not been attributed conclusively to decoder token termination or serialization. No character was silently repaired or discarded for scoring.

The two valid `m1-b3-000` outputs still miss the frozen paracetamol alias. Large-v3 has not been selected for the clinical app or admitted to the full 160-recording benchmark. Addressing valid output termination and requalifying the implementation is a prerequisite to that comparison.

`large_v3_cpu_review/` recomputes comparison metrics using only the two recordings with valid output from every model. Its status includes resource use from all four processes. Its provenance records the input-prediction hash and the summary code hash. The earlier run outputs remain available. These two common recordings are clean/noisy variants of one conversation, so they provide insufficient evidence for a general model ranking.

Each CLI invocation reloads Large-v3. Its wall time includes loading. The existing model benchmark excludes loading from per-recording latency. Keep that difference explicit in any later comparison.

## Human execution prepared

`listening-review/participant/` contains 12 clean synthetic recordings, one from every development family, plus separate blank reviewer sheets. Selection is reproducible and independent of observed errors. The participant sees anonymous clip identifiers and receives no expected text or model predictions. The facilitator key is stored outside that folder. Each copy was checked against its original hash.

A Kannada-speaking volunteer can complete reviewer A first. Reviewer B and adjudication can follow when an independent second reviewer is available. Keep unreviewed and disputed entries marked accordingly. Preparing the packet does not count as completed human validation. Fresh human-speaker recordings will require their own collection and evaluation design.

`docs/ENDSEM_EXECUTION.md` describes concrete group responsibilities and the evidence to retain. Start by recording what was actually heard, then determine whether a mismatch originated in the reference, TTS pronunciation, recognition, medicine alias matching or extraction.

## Software validation

The isolated API regression run passed 1,547 tests with three model-dependent tests deselected. The three real model/database paths were checked separately, with successful results for each adapter. A further targeted run passed all 12 model-selection and qualification-report checks, including the partial-completion comparison case. Changed Python files passed Ruff.

The initial broad regression exposed a test-readiness defect: any HTTP 404 on port 8000 counted as an available MaatuMitra API. The probe now requires the expected 405 response, and live role tests accept the existing `M6_TEST_API_URL` override. The passing run used an isolated synthetic database and API port 18329.

## Next decisions

Use the listening review to establish what the synthetic speech says before changing aliases or judging semantic medicine correctness. Investigate the Large-v3 invalid output termination using the retained CLI outputs. Only after qualification should a larger-model result be compared over all 160 recordings. The fixed-vocabulary experiment should keep the decoder, inputs and scoring frozen and measure extra medicine insertions alongside recovered names.

Sources for the downloaded implementation and model are the [whisper.cpp project](https://github.com/ggml-org/whisper.cpp) and its [published model repository](https://huggingface.co/ggerganov/whisper.cpp). [SraVaani 1.0](https://huggingface.co/ARTPARK-IISc/SraVaani-1.0) still requires publisher access approval. The current work uses free local inference.
