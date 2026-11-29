# integration

Boundary and end-to-end checks (integration-qa, Phase C1). Only this folder may import several modules.

- `verifier_adapter.py`: `verify_record(record) -> verdict`, loaded by m5 with
  `MAATUMITRA_VERIFIER=integration.verifier_adapter:verify_record`. Finds the transcript in
  `MAATUMITRA_TRANSCRIPT_DIRS` (default `data/transcripts/gold`) and calls m4. Fails closed (one flag).
- `boundary.py`: validates samples of every cross-module output (`uv run python -m integration.boundary`).
- `e2e.py`: 10 seeded DEV conversations through the real HTTP API (`uv run python -m integration.e2e`).
  Start the DB first: `bash m5_backend/scripts/db_up.sh`; stop it: `bash m5_backend/scripts/db_down.sh`.
- Tests: `uv run pytest integration -q` (DB tests skip with a message when PostgreSQL is down).
- Results: `results/integration/e2e_dev.md`, `results/integration/boundary_checks.md`.

## Live synthetic audio upload (2026-11-14)

`python -m integration.live_app` serves the existing authenticated API plus `POST /pipeline/audio?patient_id=<uuid>&synthetic=true` on loopback. The body is a PCM WAV (8–48 kHz, 1–2 channels, <=120 seconds, <=20 MB). The route checks authenticated role and patient access before inference, runs the pinned Kannada model, extracts a v2 draft, stores the encounter-bound transcript, and verifies the draft using the existing server gate. It never saves or approves a record. The Streamlit live recording screen calls this route and opens the draft; review loads the actual transcript and protected audio from the API.

Preparation: `uv sync --locked --extra asr --extra tts`, then `python -m integration.prepare_model --out <local-model-directory>` and set `MAATUMITRA_ASR_MODEL_DIR`, `M5_AUDIO_DIR`, and `M5_TRANSCRIPT_DIR` in the ignored `.env`. Start PostgreSQL and initialise the sandbox DB first. `python -m integration.launch` starts both API and UI; open http://127.0.0.1:8501. Login uses a synthetic user UUID from `m5_backend/seed/synthetic_users.json` and the local `MOCK_LOGIN_PASSWORD` from `.env`.

Verified here: actual model inference on one synthetic DEV WAV; upload orchestration and failure tests; UI tests. Full upload-to-database/save remains pending until PostgreSQL starts outside the Codex sandbox. These unit tests are not an independent access-control evaluation.

## End-sem local model selection

Set `MAATUMITRA_ASR_MODEL` together with `MAATUMITRA_ASR_MODEL_DIR` to choose a supported pinned adapter. The default model name remains `whisper-small-vaani-kannada` for existing directory-only configurations. See `docs/ENDSEM_EXECUTION.md` for the selected local model, qualification results and the independent listening-review packet.
