"""Actual local ASR + PostgreSQL workflow; simulated approval is a software test only."""

import importlib.util
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from integration.live_app import attach_audio_pipeline, speech_adapter
from integration.pipeline import write_json
from integration.verifier_adapter import verify_record
from m2_asr.asr.models import MODELS
from m5_backend.app.auth import issue_token
from m5_backend.app.config import load_settings, read_env_file
from m5_backend.app.main import create_app
from m5_backend.scripts.dbtool import prepare_test_database, probe

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [pytest.mark.needs_db, pytest.mark.needs_model]


@pytest.fixture(autouse=True)
def clear_recognizer_cache():
    speech_adapter.cache_clear()
    yield
    speech_adapter.cache_clear()


@pytest.mark.parametrize(
    "model_name,package,directory",
    [
        ("whisper-small-vaani-kannada", "faster_whisper", "vaani-ct2"),
        ("indicconformer-kannada-int8", "sherpa_onnx", "indicconformer-kannada-int8"),
        ("vaani-fastconformer-kannada-int8", "onnx_asr", "vaani-fastconformer-kannada-int8"),
        ("v8", None, None),
    ],
)
def test_real_audio_to_draft_review_and_database_save(
    tmp_path, monkeypatch, model_name, package, directory
):
    settings = load_settings()
    ready, reason = probe(settings)
    if not ready:
        pytest.skip(reason)
    if model_name == "v8":  # the app's default recognizer
        monkeypatch.setenv("MAATUMITRA_ASR_ENGINE", "v8")
        speech_adapter.cache_clear()
        try:
            speech_adapter()
        except Exception as exc:  # weights, onnx runtime, decoder or language model missing
            pytest.skip(f"round-v8 recognizer unavailable: {exc}")
    else:  # any checkpoint through m2_asr.asr.factory
        base = os.environ.get("MAATUMITRA_ASR_CANDIDATE_DIR") or read_env_file().get(
            "MAATUMITRA_ASR_CANDIDATE_DIR", ""
        )
        model_dir = (Path(base) if base else ROOT.parent / "runtime/models") / directory
        if not (model_dir / MODELS[model_name].get("weights", "model.bin")).is_file() or not (
            importlib.util.find_spec(package)
        ):
            pytest.skip("local Kannada model/ASR extra unavailable")
        monkeypatch.setenv("MAATUMITRA_ASR_ENGINE", "model")
        monkeypatch.setenv("MAATUMITRA_ASR_MODEL", model_name)
        monkeypatch.setenv("MAATUMITRA_ASR_MODEL_DIR", str(model_dir))
        speech_adapter.cache_clear()
    wav = ROOT / "data/audio/tts/dev/mms_kan_base/clean/m1-c4-001.wav"
    if not wav.is_file():
        pytest.skip("synthetic DEV smoke WAV unavailable")
    env = prepare_test_database(settings, "maatumitra_audio_test", tmp_path / "audio")
    app = create_app(env.settings, env.api_db, env.directory, env.audio_dir, verifier=verify_record)
    attach_audio_pipeline(app, env.settings, speech_adapter)
    raw = wav.read_bytes()
    with TestClient(app) as client:

        def headers(key):
            return {
                "Authorization": "Bearer " + issue_token(env.settings, env.directory.by_key(key))
            }

        patients = client.get("/patients", headers=headers("P1")).json()
        patient = patients[0]["id"]
        path = f"/pipeline/audio?patient_id={patient}&synthetic=true"
        assert client.post(path, content=raw).status_code == 401
        assert client.post(path, content=raw, headers=headers("R1")).status_code == 403
        assert client.post(path, content=raw, headers=headers("Ph1")).status_code == 403
        assert client.post(path, content=raw, headers=headers("P3")).status_code == 404
        uploaded = client.post(path, content=raw, headers=headers("P1"))
        assert uploaded.status_code == 201, uploaded.text
        out = uploaded.json()
        assert out["requires_human_review"] and out["status"] == "draft"
        rid = out["record_id"]
        stored = client.get(f"/records/{rid}", headers=headers("P1")).json()
        assert stored["status"] == "draft" and stored["approved_by"] is None
        items = [
            item for key in ("symptoms", "medications", "advice") for item in stored["json"][key]
        ]
        assert items, "The live workflow test must exercise actual extracted evidence"
        if model_name == "v8":
            assert out["transcript"]["model"]["name"] == "indicconformer-kannada-int8"
            # The v8 recognizer gives no word timings: snippets say "no timing available".
            assert all(item["evidence"]["audio_start"] is None for item in items)
            sugg_path = f"/records/{rid}/drug-suggestions"
            got = client.get(sugg_path, headers=headers("P1"))
            assert got.status_code == 200 and got.json()["suggestions"] == out["drug_suggestions"]
            assert client.get(sugg_path).status_code == 401
            assert client.get(sugg_path, headers=headers("P3")).status_code == 404
            for key in ("R1", "Ph1"):
                assert client.get(sugg_path, headers=headers(key)).status_code == 403
            # A suggestion never becomes a medication row by itself.
            record_drugs = {m["drug"] for m in stored["json"]["medications"]}
            in_text = {
                m["drug"] for m in stored["json"]["medications"] if m["evidence"]["span_text"]
            }
            assert record_drugs == in_text
        else:
            assert out["transcript"]["model"]["name"] == model_name
            if model_name == "whisper-small-vaani-kannada":
                assert any(item["evidence"]["audio_start"] is not None for item in items)
            else:
                assert all(item["evidence"]["audio_start"] is None for item in items)
        transcript = client.get(f"/records/{rid}/transcript", headers=headers("P1"))
        assert transcript.status_code == 200 and transcript.json() == out["transcript"]
        # Reference scoring uses this exact protected transcript and cannot approve it.
        comparison_path = f"/records/{rid}/transcript/compare"
        reference = {"reference_text": out["transcript"]["text"]}
        compared = client.post(comparison_path, headers=headers("P1"), json=reference)
        assert compared.status_code == 200, compared.text
        assert compared.json()["metrics"]["cer"] == 0
        assert compared.json()["recognized_text"] == out["transcript"]["text"]
        assert client.post(comparison_path, json=reference).status_code == 401
        assert (
            client.post(comparison_path, headers=headers("P3"), json=reference).status_code == 404
        )
        for key in ("R1", "Ph1"):
            assert (
                client.post(comparison_path, headers=headers(key), json=reference).status_code
                == 403
            )
        after_comparison = client.get(f"/records/{rid}", headers=headers("P1")).json()
        assert after_comparison["status"] == "draft" and after_comparison["approved_by"] is None
        audio = client.get(f"/encounters/{out['encounter_id']}/audio", headers=headers("P1"))
        assert audio.status_code == 200 and audio.content == raw
        assert client.get(f"/records/{rid}/transcript", headers=headers("P3")).status_code == 404
        assert (
            client.get(
                f"/encounters/{out['encounter_id']}/audio", headers=headers("P3")
            ).status_code
            == 404
        )
        verdict = out["verdict"]
        assert any(
            c["status"] == "flag" and c["reason"].startswith("manual_audio_review_required:")
            for c in verdict["verdict"]["checks"]
        )
        body = {"verdict_id": verdict["verdict_id"], "resolutions": []}
        assert (
            client.post(f"/records/{rid}/save", headers=headers("N1"), json=body).status_code == 403
        )
        flags = sorted(
            {
                (c["check_id"], c["field_path"])
                for c in verdict["verdict"]["checks"]
                if c["status"] == "flag"
            }
        )
        if flags:
            assert (
                client.post(f"/records/{rid}/save", headers=headers("P1"), json=body).status_code
                == 409
            )
        # Simulate explicit per-field physician confirmations to test the server gate.
        # This does not represent a human/clinical review of the transcript.
        body["resolutions"] = [
            {"check_id": c, "field_path": p, "action": "confirmed"} for c, p in flags
        ]
        saved = client.post(f"/records/{rid}/save", headers=headers("P1"), json=body)
        assert saved.status_code == 200 and saved.json()["status"] == "saved", saved.text
        stored = client.get(f"/records/{rid}", headers=headers("P1")).json()
        assert stored["approved_by"] == str(env.directory.by_key("P1").id)
        summary = {
            "source": wav.relative_to(ROOT).as_posix(),
            "actual_asr": True,
            "model": out["transcript"]["model"],
            "latency_ms": out["transcript"]["latency_ms"],
            "draft_before_approval": True,
            "n_flags": len(flags),
            "saved_after_simulated_explicit_review": True,
            "unauthenticated_upload_denied": True,
            "unauthorized_role_upload_denied": True,
            "other_facility_audio_and_transcript_denied": True,
            "label": "automated software workflow test; no human/clinical validation",
        }
        print(json.dumps(summary))
        write_json(summary, tmp_path / "live_audio_summary.json")
        # Optional explicit artifact destination; ordinary tests do not touch tracked outputs.
        if os.environ.get("LIVE_AUDIO_REPORT"):
            destination = Path(os.environ["LIVE_AUDIO_REPORT"])
            write_json(summary, destination.with_stem(destination.stem + "-" + model_name))
    speech_adapter.cache_clear()
