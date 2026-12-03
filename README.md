# MaatuMitra

A local Kannada speech-scribing **class prototype** for studying evidence-linked documentation, human review, access control and antibiotic-awareness cards. Use synthetic conversations only. Kannada and clinical validation are future work. This is not a clinical deployment.

The live flow is implemented: authenticated synthetic WAV upload → pinned local Kannada ASR → record.v2 draft with quoted evidence → deterministic checks → explicit physician review → PostgreSQL save and audit. A separate fixture-based mock mode is available. The software can work while its scientific hypotheses fail; read the final report for measured limitations.

The successor class package is documented in [the v2 report](docs/CLASS_REPORT_V2.md) and [five-minute rehearsal/code guide](docs/REHEARSAL_AND_CODE_STUDY_V2.md). It adds real word timing, a reject-only non-speech guard, explicit audio-review attestation and live pharmacist/researcher screens. The original release and failed safety results remain unchanged. New decoder comparisons use DEV only: `results/v2/asr_dev/summary.json`.

## Run the existing local setup

Start the project PostgreSQL service first, then from this repository:

```bash
.venv/bin/python -m integration.launch
```

Open http://127.0.0.1:8501. Choose a synthetic account (the selector fills its public UUID), then supply your local `MOCK_LOGIN_PASSWORD` from the ignored `.env`. Use the physician `P1` account to demonstrate review/save. On the recording screen choose a visible synthetic patient, upload a PCM WAV (8–48 kHz, <=2 minutes, <=20 MB), confirm that it is synthetic, and click **Transcribe audio and create draft**. A sample is `data/audio/tts/dev/mms_kan_base/clean/m1-i4-003.wav`. Review the actual transcript and audio, address every flag, then save. Only the physician role can approve. Never simulate native/clinical approval merely to complete a presentation.

The ASHA and nurse roles create drafts; the physician approves; pharmacists retrieve only active-patient medication orders; researchers use the consented pseudonymous export. PostgreSQL forces role and row access restrictions. Research exports minimise identifiers, but formal re-identification risk has not been independently assessed.

The live counselling screen queries the helper. Normal mode serves reviewed cards only, and currently abstains because no cards have clinician review. An explicit class-demo checkbox permits clearly labelled draft cards. Dose/diagnosis questions are refused. No Kannada or clinical validation is implied by a demo answer.

## Fresh setup

Requirements: Python 3.11, uv, GNU make, ffmpeg and PostgreSQL 16. All models run locally; no paid API is used.

```bash
uv sync --locked --extra asr --extra tts --extra data
cp .env.example .env
# Fill .env with local random secrets and database/audio/model paths.
# Keep .env out of version control.
uv run --no-sync python -m integration.prepare_model --out /absolute/local/model-directory
```

Set `MAATUMITRA_ASR_MODEL_DIR` to that output, `M5_AUDIO_DIR` and `M5_TRANSCRIPT_DIR` to local storage, and `MAATUMITRA_VERIFIER=integration.verifier_adapter:verify_record`. Configure PostgreSQL bootstrap, owner and API credentials separately. Use PostgreSQL 16 via Docker Compose or a native installation; see `m5_backend/README.md`. The local macOS setup uses official PostgreSQL 16.16 source, compiled with checksum verification. Codex's sandbox cannot initialise PostgreSQL shared memory, so the provided database launcher must run in Terminal.

On a fresh empty project database, run `uv run --no-sync python -m m5_backend.scripts.dbtool all` to create roles, migrate and seed. **That command recreates the configured database**; use it only for a new disposable sandbox. It is not part of ordinary app startup.

Audio and model weights are not tracked in Git. Retain the original snapshot's synthetic audio, or rebuild it from the pinned recipes. On this Mac 2,112 held-out clean/noise files reproduced their frozen hashes; speed variants have a platform/FFmpeg mismatch and are excluded from the final small held-out ASR subset. Never change test.lock to make a mismatching file pass. The README files in each module document its standalone/mock commands.

`python -m integration.regenerate_audio_v2` reconstructs missing variants from the stored clean sources. Exact hashes restore the original path; differing current-platform bytes receive separate v2 paths/hashes in `results/v2/audio_regeneration.json`. All indexed variants are now locally available through this mapping. The original-byte hash contract is preserved, and regeneration does not mean all variants have been evaluated.

## Reproduce checks and metrics

```bash
uv run --no-sync pytest -q
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync python -m contracts.validate --check-fixtures fixtures
uv run --no-sync python -m m5_backend.matrix.run
uv run --no-sync python -m m7_eval run
```

`make eval` recomputes development tables from saved raw results. See `results/m7_eval/dev/` and `results/m7_eval/test/` for development and frozen-test reports. Their populations and contracts differ; do not pool their denominators. `docs/HELDOUT_PROTOCOL.md` fixes the small test speech sample and discloses the helper test contamination. `make eval-test` is a guarded, logged experiment and refuses to overwrite existing held-out ASR outputs; inspect the published results rather than repeatedly testing or tuning on the frozen split.

Native Kannada review, clinical review, an independent security review, real-speaker validation and a consented usability study are future work. AI-assisted reviews are labelled `ai_simulated_review`. See `docs/ai_usage.md`, `docs/licences.md`, `HUMAN_TODO.md` and `docs/DECISIONS_EXPLAINED.md`. A repository-wide publication licence has not been chosen by the owners.

The integration test server defaults to port 18081 and refuses occupied ports. Live app tests use the demo API on port 8000; start `integration.launch` first to include them. Database/model/Ollama-dependent tests explicitly skip if those optional local services are absent; inspect the final summary instead of treating skips as passes.
