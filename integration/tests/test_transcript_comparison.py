"""Reference scoring uses the protected transcript, without recognition or record writes."""

import uuid

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from integration.live_app import attach_audio_pipeline
from integration.trace_examples import trace
from m5_backend.app.auth import Principal
from m5_backend.app.config import Settings
from m5_backend.app.main import ApiError, principal


@pytest.fixture
def comparison(tmp_path):
    app = FastAPI()
    example = trace("m1-b3-000", "beam3", "clean")
    state = {"role": "physician", "allowed": True, "reads": []}
    rid = str(uuid.uuid4())
    app.dependency_overrides[principal] = lambda: Principal(
        uuid.uuid4(), state["role"], uuid.uuid4()
    )

    @app.exception_handler(ApiError)
    async def error_handler(request, exc):
        return JSONResponse({"error": exc.message}, status_code=exc.status)

    @app.get("/records/{record_id}/transcript")
    def protected_transcript(record_id: str, request: Request):
        state["reads"].append((record_id, request.headers.get("authorization")))
        if record_id != rid or not state["allowed"]:
            raise ApiError(404)
        return example["transcript"]

    def no_recognition():
        pytest.fail("Scoring a reference must not run recognition")

    attach_audio_pipeline(app, Settings(audio_dir=str(tmp_path)), no_recognition)
    with TestClient(app) as client:
        yield client, state, rid, example, tmp_path


def post(client, rid, reference, **extra):
    return client.post(
        f"/records/{rid}/transcript/compare",
        json={"reference_text": reference, **extra},
        headers={"Authorization": "Bearer comparison-test"},
    )


def test_real_kannada_dev_example_keeps_the_known_error_count(comparison):
    client, state, rid, example, directory = comparison
    response = post(client, rid, example["reference_text"])
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["metrics"]["char_edits"] == 9
    assert result["metrics"]["ref_chars"] == 64
    assert result["metrics"]["cer"] == pytest.approx(9 / 64)
    assert result["recognized_text"] == example["transcript"]["text"]
    assert result["reference_source"] == "user_supplied"
    assert state["reads"] == [(rid, "Bearer comparison-test")]
    assert not list(directory.iterdir()), "Reference scoring must not persist files"


def test_exact_reference_scores_zero_and_unknown_record_stays_hidden(comparison):
    client, _, rid, example, _ = comparison
    exact = post(client, rid, example["transcript"]["text"]).json()
    assert exact["metrics"]["cer"] == exact["metrics"]["wer"] == 0
    assert post(client, str(uuid.uuid4()), example["reference_text"]).status_code == 404


@pytest.mark.parametrize("role", ["pharmacist", "researcher"])
def test_restricted_roles_cannot_use_scoring_to_read_a_transcript(comparison, role):
    client, state, rid, example, _ = comparison
    state["role"] = role
    assert post(client, rid, example["reference_text"]).status_code == 403
    assert state["reads"] == []


def test_denied_transcript_does_not_expose_scores_or_text(comparison):
    client, state, rid, example, _ = comparison
    state["allowed"] = False
    denied = post(client, rid, example["reference_text"])
    assert denied.status_code == 404
    assert denied.json() == {"error": "not found"}


@pytest.mark.parametrize("reference", ["", " \n\t", "\u200b\u200c", "x" * 4001])
def test_empty_or_oversized_reference_is_refused(comparison, reference):
    client, _, rid, _, _ = comparison
    assert post(client, rid, reference).status_code == 422


def test_caller_cannot_substitute_a_hypothesis_for_the_stored_output(comparison):
    client, state, rid, _, _ = comparison
    assert post(client, rid, "reference", recognized_text="fake answer").status_code == 422
    assert state["reads"] == []
