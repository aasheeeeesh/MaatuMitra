"""Upload orchestration and failure boundaries; database/RLS is tested separately."""

import io
import uuid
import wave

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from integration.live_app import attach_audio_pipeline
from m2_asr.asr.base import build_transcript
from m5_backend.app.auth import Principal
from m5_backend.app.config import Settings
from m5_backend.app.main import ApiError, principal


def wav_bytes():
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\0\0" * 1600)
    return b.getvalue()


@pytest.fixture
def upload(tmp_path):
    app = FastAPI()
    state = {"role": "physician", "patient_allowed": True, "records": [], "asr_calls": 0}
    pid, eid, rid = [str(uuid.uuid4()) for _ in range(3)]
    app.dependency_overrides[principal] = lambda: Principal(
        uuid.uuid4(), state["role"], uuid.uuid4()
    )

    @app.exception_handler(ApiError)
    async def api_error(request, exc):
        return JSONResponse({"error": exc.message}, status_code=exc.status)

    @app.get("/patients/{patient_id}")
    def patient(patient_id: str):
        if not state["patient_allowed"]:
            raise ApiError(404)
        return {"id": patient_id}

    @app.post("/encounters")
    def encounter():
        return {"id": eid}

    @app.post("/records")
    async def record(request: Request):
        state["records"].append(await request.json())
        return {"id": rid}

    @app.post("/records/{record_id}/verify")
    def verify():
        return {"verdict_id": str(uuid.uuid4())}

    class Adapter:
        def transcribe(self, path, audio_id, source):
            state["asr_calls"] += 1
            return build_transcript(
                audio_id, source, "fixture", "fixture", "ಜ್ವರ ಇದೆ. ಕೆಮ್ಮು ಇಲ್ಲ.", 1, 0.1, "fixture"
            )

    settings = Settings(audio_dir=str(tmp_path / "audio"))
    attach_audio_pipeline(app, settings, lambda: Adapter())
    with TestClient(app) as client:
        yield client, state, pid, eid, rid, tmp_path


def post(client, pid, **kwargs):
    return client.post(
        "/pipeline/audio",
        params={"patient_id": pid, "synthetic": "true"},
        headers={"Authorization": "Bearer fixture"},
        **kwargs,
    )


def test_uploaded_audio_creates_valid_draft_and_matching_transcript(upload):
    client, state, pid, eid, rid, directory = upload
    response = post(client, pid, content=wav_bytes())
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["record_id"] == rid and result["requires_human_review"]
    assert result["status"] == "draft" and state["asr_calls"] == 1
    record = state["records"][0]["record"]
    assert record["status"] == "draft" and record["patient_ref"] == pid
    assert (directory / "audio" / f"{eid}.wav").read_bytes() == wav_bytes()
    assert (directory / "audio/transcripts" / f"{eid}.json").is_file()


@pytest.mark.parametrize("role", ["pharmacist", "researcher"])
def test_roles_without_scribe_access_are_denied_before_inference(upload, role):
    client, state, pid, *_ = upload
    state["role"] = role
    assert post(client, pid, content=wav_bytes()).status_code == 403
    assert state["asr_calls"] == 0 and not state["records"]


def test_hidden_patient_cannot_trigger_transcription(upload):
    client, state, pid, *_ = upload
    state["patient_allowed"] = False
    assert post(client, pid, content=wav_bytes()).status_code == 404
    assert state["asr_calls"] == 0 and not state["records"]


def test_invalid_audio_is_refused_before_inference(upload):
    client, state, pid, *_ = upload
    assert post(client, pid, content=b"not audio").status_code == 422
    assert state["asr_calls"] == 0 and not state["records"]


def test_synthetic_confirmation_is_required(upload):
    client, state, pid, *_ = upload
    response = client.post(
        "/pipeline/audio",
        params={"patient_id": pid},
        content=wav_bytes(),
        headers={"Authorization": "Bearer fixture"},
    )
    assert response.status_code == 422
    assert state["asr_calls"] == 0 and not state["records"]


def test_helper_normal_mode_refuses_unreviewed_content(upload):
    client, *_ = upload
    answer = client.post("/helper/ask", json={"question": "hand hygiene"}).json()
    assert answer["abstain"] and answer["reason"] == "no_approved_cards"


def test_helper_demo_still_refuses_dosing(upload):
    client, *_ = upload
    answer = client.post(
        "/helper/ask", json={"question": "What dose of amoxicillin should I take?", "demo": True}
    ).json()
    assert answer["abstain"] and answer["card_id"] is None
