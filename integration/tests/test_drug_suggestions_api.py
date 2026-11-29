"""Upload path with a suggesting recognizer, and the drug-suggestions endpoint."""

import json
import uuid

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from integration.live_app import attach_audio_pipeline
from integration.tests.test_audio_upload import post, wav_bytes
from m2_asr.asr.base import build_transcript
from m5_backend.app.auth import Principal
from m5_backend.app.config import Settings
from m5_backend.app.main import ApiError, principal

PLAIN = "ಯಾರ ಸಟ ಮಾಲ್ ಒಂದು ಮಾತ್ರೆ ದಿನಕ್ಕೆ ಮೂರು ಸಾರಿ"
SUGGESTION = {
    "drug": "paracetamol",
    "status": "unconfirmed suggestion; check the audio",
    "plain_span": {"start": 0, "end": 11, "text": "ಯಾರ ಸಟ ಮಾಲ್"},
    "biased_text": "ಪ್ಯಾರಸಿಟಮಾಲ್",
}


@pytest.fixture
def api(tmp_path):
    app = FastAPI()
    state = {"role": "physician", "records": [], "transcript_status": 200}
    pid, eid, rid = [str(uuid.uuid4()) for _ in range(3)]
    app.dependency_overrides[principal] = lambda: Principal(
        uuid.uuid4(), state["role"], uuid.uuid4()
    )

    @app.exception_handler(ApiError)
    async def api_error(request, exc):
        return JSONResponse({"error": exc.message}, status_code=exc.status)

    @app.get("/patients/{patient_id}")
    def patient(patient_id: str):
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

    @app.get("/records/{record_id}/transcript")
    def transcript(record_id: str):
        if state["transcript_status"] != 200:
            raise ApiError(state["transcript_status"])
        return json.loads((tmp_path / "audio/transcripts" / f"{eid}.json").read_text("utf-8"))

    class Adapter:
        def transcribe_with_suggestions(self, path, audio_id, source):
            t = build_transcript(audio_id, source, "fixture", "fixture", PLAIN, 1, 0.1, "fixture")
            return t, [dict(SUGGESTION)]

    attach_audio_pipeline(app, Settings(audio_dir=str(tmp_path / "audio")), lambda: Adapter())
    with TestClient(app) as client:
        yield client, state, pid, eid, rid, tmp_path


def test_upload_keeps_suggestions_out_of_transcript_and_record(api):
    client, state, pid, eid, _rid, tmp = api
    r = post(client, pid, content=wav_bytes())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["transcript"]["text"] == PLAIN
    assert body["drug_suggestions"] == [SUGGESTION]
    record = state["records"][0]["record"]
    assert not any(m["drug"] == "paracetamol" for m in record["medications"])
    stored = json.loads((tmp / "audio/transcripts" / f"{eid}.suggestions.json").read_text("utf-8"))
    assert stored["suggestions"] == [SUGGESTION] and stored["status"].startswith("unconfirmed")
    transcript = json.loads((tmp / "audio/transcripts" / f"{eid}.json").read_text("utf-8"))
    assert "suggestions" not in transcript


def get(client, rid):
    return client.get(
        f"/records/{rid}/drug-suggestions", headers={"Authorization": "Bearer fixture"}
    )


def test_endpoint_returns_matching_suggestions_for_scribe_roles(api):
    client, state, pid, _eid, rid, _ = api
    post(client, pid, content=wav_bytes())
    for role in ("physician", "nurse", "asha"):
        state["role"] = role
        r = get(client, rid)
        assert r.status_code == 200 and r.json()["suggestions"] == [SUGGESTION]


@pytest.mark.parametrize("role", ["pharmacist", "researcher"])
def test_endpoint_refuses_other_roles(api, role):
    client, state, pid, _eid, rid, _ = api
    post(client, pid, content=wav_bytes())
    state["role"] = role
    assert get(client, rid).status_code == 403


def test_endpoint_follows_transcript_access_and_drops_stale_spans(api):
    client, state, pid, eid, rid, tmp = api
    post(client, pid, content=wav_bytes())
    state["transcript_status"] = 404  # hidden by RLS -> hidden here too
    assert get(client, rid).status_code == 404
    state["transcript_status"] = 200
    path = tmp / "audio/transcripts" / f"{eid}.suggestions.json"
    data = json.loads(path.read_text("utf-8"))
    data["suggestions"][0]["plain_span"]["text"] = "something else"
    path.write_text(json.dumps(data), "utf-8")
    assert get(client, rid).json()["suggestions"] == []
