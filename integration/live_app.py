"""Local synthetic-audio upload -> real ASR -> draft -> existing review/save API.

All database operations use the caller's authenticated API and forced RLS. Only
integration imports multiple modules. Uploaded audio is never approved here.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import uuid
import wave
from functools import lru_cache
from pathlib import Path

import httpx
from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from contracts.validate import validate_doc
from integration.verifier_adapter import verify_record
from m3_extract.rules import extract
from m5_backend.app.config import load_settings, read_env_file
from m5_backend.app.main import ApiError, Auth, create_app

MAX_BYTES = 20 * 1024 * 1024
MAX_SECONDS = 120


class CounsellingQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=1000)
    demo: bool = False


class TranscriptReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reference_text: str = Field(min_length=1, max_length=4000)


@lru_cache(maxsize=2)
def counselling_helper(demo: bool):
    from m8_helper.helper import Helper, TfidfRetriever, load_cards

    cards = load_cards(Path(__file__).resolve().parents[1] / "m8_helper/cards")
    return Helper(cards, TfidfRetriever(cards), threshold=0.28, mode="demo" if demo else "normal")


ROLE_ENCOUNTER = {
    "asha": "asha_household_visit",
    "nurse": "nurse_consult",
    "physician": "physician_consult",
}


@lru_cache(maxsize=1)
def speech_adapter():
    """The app's recognizer. Default since round v8: IndicConformer beam text with a protected
    Wikipedia language model + unconfirmed drug suggestions (integration/speech_v8.py).
    MAATUMITRA_ASR_ENGINE=v6 restores the round-v6 text; =whisper the earlier
    whisper-small-vaani-kannada recognizer; =model any checkpoint supported by
    m2_asr.asr.factory, named in MAATUMITRA_ASR_MODEL (teammate handoff, 29 Nov)."""
    config = read_env_file()
    engine = os.environ.get("MAATUMITRA_ASR_ENGINE") or config.get("MAATUMITRA_ASR_ENGINE", "v8")
    if engine == "v8":
        from integration.speech_v8 import ProtectedLmRecognizer

        return ProtectedLmRecognizer()
    if engine == "v6":
        from integration.speech_v6 import SuggestingRecognizer

        return SuggestingRecognizer()
    if engine not in ("whisper", "model"):
        raise RuntimeError("MAATUMITRA_ASR_ENGINE must be 'v8', 'v6', 'whisper' or 'model'")
    from m2_asr.asr.factory import create_adapter

    name = "whisper-small-vaani-kannada"
    if engine == "model":
        name = os.environ.get("MAATUMITRA_ASR_MODEL") or config.get("MAATUMITRA_ASR_MODEL", name)
    model_dir = os.environ.get("MAATUMITRA_ASR_MODEL_DIR") or config.get(
        "MAATUMITRA_ASR_MODEL_DIR", ""
    )
    if not model_dir:
        raise RuntimeError("Run integration.prepare_model and set MAATUMITRA_ASR_MODEL_DIR")
    return create_adapter(name, model_dir)


def check_wav(raw: bytes) -> float:
    try:
        with wave.open(io.BytesIO(raw)) as w:
            duration = w.getnframes() / w.getframerate()
            if (
                w.getcomptype() != "NONE"
                or w.getnchannels() not in (1, 2)
                or w.getsampwidth() not in (2, 3, 4)
                or not 8000 <= w.getframerate() <= 48000
                or not 0 < duration <= MAX_SECONDS
            ):
                raise ValueError("unsupported WAV")
            if (
                len(w.readframes(w.getnframes()))
                != w.getnframes() * w.getnchannels() * w.getsampwidth()
            ):
                raise ValueError("truncated WAV")
            return duration
    except (wave.Error, EOFError, ZeroDivisionError) as exc:
        raise ValueError("invalid WAV") from exc


def attach_audio_pipeline(app, settings, adapter_factory=speech_adapter):
    """Attach to the existing API; adapter injection is for tests only."""
    audio_root = Path(settings.audio_dir).resolve()
    transcript_root = Path(settings.transcript_dir or audio_root / "transcripts").resolve()
    semaphore = asyncio.Semaphore(1)

    @app.post("/records/{record_id}/transcript/compare")
    async def compare_transcript(
        record_id: uuid.UUID, body: TranscriptReference, request: Request, p: Auth
    ):
        from m7_eval.asr_metrics import utterance_metrics
        from m7_eval.textnorm import compare_norm

        if p.role not in ROLE_ENCOUNTER:
            raise ApiError(403)
        headers = {"Authorization": request.headers["authorization"]}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://local", headers=headers
        ) as client:
            # Reuse the protected transcript route and its RLS checks. The caller
            # supplies only a reference, never a replacement recognizer output.
            response = await client.get(f"/records/{record_id}/transcript")
        if response.status_code != 200:
            raise ApiError(response.status_code)
        if not compare_norm(body.reference_text):
            raise ApiError(422, "Enter the reference words spoken in this recording.")
        recognized = response.json()["text"]
        metrics = await run_in_threadpool(utterance_metrics, body.reference_text, recognized)
        return {
            "record_id": str(record_id),
            "reference_source": "user_supplied",
            "reference_text": body.reference_text,
            "recognized_text": recognized,
            "metrics": metrics,
        }

    @app.get("/records/{record_id}/drug-suggestions")
    async def drug_suggestions(record_id: uuid.UUID, request: Request, p: Auth):
        """Unconfirmed drug-name suggestions for a record's transcript. Access goes through the
        protected transcript route (RLS); pharmacist/researcher roles are refused. A suggestion
        is returned only if its span still matches the stored transcript text."""
        if p.role not in ROLE_ENCOUNTER:
            raise ApiError(403)
        headers = {"Authorization": request.headers["authorization"]}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://local", headers=headers
        ) as client:
            response = await client.get(f"/records/{record_id}/transcript")
        if response.status_code != 200:
            raise ApiError(response.status_code)
        transcript = response.json()
        try:
            audio_id = str(uuid.UUID(transcript["audio_id"]))
        except (KeyError, ValueError):
            return {"record_id": str(record_id), "available": False, "suggestions": []}
        stored = transcript_root / f"{audio_id}.suggestions.json"
        if not stored.is_file():
            return {"record_id": str(record_id), "available": False, "suggestions": []}
        data = json.loads(stored.read_text(encoding="utf-8"))
        text = transcript["text"]
        kept = [
            s
            for s in data.get("suggestions", [])
            if text[s["plain_span"]["start"] : s["plain_span"]["end"]] == s["plain_span"]["text"]
        ]
        return {
            "record_id": str(record_id),
            "available": True,
            "status": "unconfirmed suggestions; not part of the record",
            "suggestions": kept,
        }

    @app.post("/helper/ask")
    def ask_counselling(body: CounsellingQuestion, p: Auth):
        if p.role not in ROLE_ENCOUNTER:
            raise ApiError(403)
        return counselling_helper(body.demo).ask(body.question)

    @app.post("/pipeline/audio", status_code=201)
    async def upload_audio(
        request: Request, p: Auth, patient_id: uuid.UUID, synthetic: bool = False
    ):
        if p.role not in ROLE_ENCOUNTER:
            raise ApiError(403)
        if not synthetic:
            raise ApiError(422, "Confirm this is synthetic audio; no patient recordings.")
        headers = {"Authorization": request.headers["authorization"]}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://local", headers=headers
        ) as client:

            async def call(method, path, body=None):
                response = await client.request(method, path, json=body)
                if response.status_code >= 400:
                    raise ApiError(response.status_code)
                return response.json()

            # Ownership is checked by RLS before reading/processing any uploaded audio.
            await call("GET", f"/patients/{patient_id}")
            raw = bytearray()
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw) > MAX_BYTES:
                    raise ApiError(413, "Audio exceeds 20 MB.")
            try:
                check_wav(bytes(raw))
            except ValueError as exc:
                raise ApiError(422, "Upload a PCM WAV, 8–48 kHz, at most 120 seconds.") from exc
            async with semaphore:
                # Validate/load the configured model before creating a draft encounter.
                try:
                    adapter = await run_in_threadpool(adapter_factory)
                except Exception as exc:
                    raise ApiError(
                        503, "Speech model unavailable; see local server log/setup."
                    ) from exc
                encounter = await call(
                    "POST",
                    "/encounters",
                    {"patient_id": str(patient_id), "encounter_type": ROLE_ENCOUNTER[p.role]},
                )
                eid = str(uuid.UUID(encounter["id"]))
                audio_root.mkdir(parents=True, exist_ok=True)
                transcript_root.mkdir(parents=True, exist_ok=True)
                path = audio_root / f"{eid}.wav"
                path.write_bytes(raw)
                if hasattr(adapter, "transcribe_with_suggestions"):
                    transcript, suggestions = await run_in_threadpool(
                        adapter.transcribe_with_suggestions, path, eid, "tts"
                    )
                else:
                    transcript = await run_in_threadpool(adapter.transcribe, path, eid, "tts")
                    suggestions = []
                if validate_doc("transcript.v1", transcript) or not transcript["text"].strip():
                    raise ApiError(422, "No valid transcript; no record created.")
                record, _ = extract(
                    transcript,
                    {"patient_ref": str(patient_id), "encounter_type": ROLE_ENCOUNTER[p.role]},
                )
                if validate_doc("record.v2", record, transcript_text=transcript["text"]):
                    raise ApiError(422, "Extraction failed validation; no record created.")
                from integration.pipeline import write_json

                write_json(transcript, transcript_root / f"{eid}.json")
                # Suggestions are stored apart from the transcript and never enter the record.
                if hasattr(adapter, "review_medicine_candidates"):
                    suggestions = adapter.review_medicine_candidates(
                        transcript, record, suggestions
                    )
                write_json(
                    {
                        "audio_id": eid,
                        "status": "unconfirmed suggestions; not part of the record",
                        "suggestions": suggestions,
                    },
                    transcript_root / f"{eid}.suggestions.json",
                )
                created = await call("POST", "/records", {"encounter_id": eid, "record": record})
                verdict = await call("POST", f"/records/{created['id']}/verify", {})
                return {
                    "record_id": created["id"],
                    "encounter_id": eid,
                    "status": "draft",
                    "requires_human_review": True,
                    "transcript": transcript,
                    "drug_suggestions": suggestions,
                    "verdict": verdict,
                }

    return app


def build_app():
    settings = load_settings()
    if not settings.audio_dir:
        raise RuntimeError("M5_AUDIO_DIR is required")
    return attach_audio_pipeline(create_app(settings, verifier=verify_record), settings)


def main():
    import uvicorn

    settings = load_settings()
    if settings.api_host != "127.0.0.1":
        raise RuntimeError("loopback only")
    uvicorn.run(build_app(), host="127.0.0.1", port=settings.api_port)


if __name__ == "__main__":
    main()
