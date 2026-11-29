"""Tests for the MaatuMitra Voice prototype (no speech model needed)."""

import io
import os
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

SERVER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER))
import extract as ex  # noqa: E402
import speech  # noqa: E402


# ------------------------------------------------------------------ extraction rules
def test_dose_written_as_digits_and_days():
    out = ex.extract("ಸೆಫಾಜೋಲಿನ್ ಸಾವಿರ ಮಿಲಿಗ್ರಾಂ ಇಂಜೆಕ್ಷನ್ ಐದು ದಿನ ಕೊಡುತ್ತೇವೆ", "kn")
    (f,) = out["fields"]
    assert (f["name"], f["dose"], f["days"], f["status"]) == ("cefazolin", "1000 mg", "5", "taken")
    assert f["antibiotic"] and f["critical"]
    assert "1000 mg injection" in out["text"]


def test_negation_marks_not_taken_and_absent():
    out = ex.extract("ಜ್ವರ ಇಲ್ಲ ಅಮಾಕ್ಸಿಸಿಲಿನ್ ತೆಗೆದುಕೊಂಡಿಲ್ಲ", "kn")
    status = {f["name"]: f["status"] for f in out["fields"]}
    assert status == {"fever": "absent", "amoxicillin": "not_taken"}


def test_near_match_is_only_a_suggestion():
    out = ex.extract("ಯಾರಸಿಟಮಾ ಎರಡು ಮಾತ್ರೆ", "kn")
    assert not out["fields"]
    assert out["suggestions"][0]["drug"] == "paracetamol"
    assert out["suggestions"][0]["status"].startswith("unconfirmed")


def test_conflicting_mentions_need_checking():
    out = ex.extract("ಕೆಮ್ಮು ಇಲ್ಲ ಹೌದು ಕೆಮ್ಮು ಮೂರು ದಿನದಿಂದ ಇದೆ", "kn")
    (f,) = out["fields"]
    assert f["status"] == "present" and f["check"] == "needs_check" and f["conflict"]


def test_low_confidence_words_are_flagged():
    words = [{"text": "ಜ್ವರ", "confidence": 0.4}, {"text": "ಇದೆ", "confidence": 0.9}]
    out = ex.extract("ಜ್ವರ ಇದೆ", "kn", words)
    assert out["fields"][0]["check"] == "needs_check"
    assert out["low_confidence_words"] == ["ಜ್ವರ"]


def test_mixed_language_hindi():
    out = ex.extract("Paracetamol पाँच सौ मिलीग्राम दो दिन लिया, antibiotic नहीं लिया", "hi")
    (f,) = out["fields"]
    assert (f["name"], f["dose"], f["days"]) == ("paracetamol", "500 mg", "2")


@pytest.mark.parametrize(
    ("lang", "text", "answer"),
    [("kn", "ಹೌದು ಸರಿ", "yes"), ("kn", "ಇಲ್ಲ ತಪ್ಪು", "no"), ("kn", "ಹ", "unclear"), ("kn", "ಹವು", "yes"), ("kn", "ಹೌದು ಹವು", "yes"), ("kn", "ಹಾ", "yes"),
     ("kn", "ಶುರು ಮಾಡಿ", "yes"), ("kn", "ಇಲ್ಲದಾ", "no"), ("kn", "ಇಲ್ಲ ಇಲ್ಲ", "no"), ("kn", "ಹಾಗಿಲ್ಲ", "unclear"),
     ("hi", "हाँ", "yes"), ("ta", "இல்லை", "no")],
)  # fmt: skip
def test_yes_no(lang, text, answer):
    assert ex.yes_no(text, lang) == answer


def test_patient_match_needs_a_close_name():
    from store import PATIENTS

    assert ex.match_patient("ರೋಗಿಯ ಹೆಸರು ಲಕ್ಷ್ಮೀ", PATIENTS, "kn")["id"] == "p1"
    assert ex.match_patient("ದಾತೋ", PATIENTS, "kn") is None


# ------------------------------------------------------------------ audio checks
def _wav(x: np.ndarray, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def test_silence_and_noise_are_not_speech():
    rng = np.random.default_rng(0)
    for x in (np.zeros(32000), 0.1 * rng.standard_normal(32000)):
        level, snr = speech.loudness(speech.read_wav(_wav(x)))
        assert level < speech.SPEECH_MIN_DBFS or snr < speech.SPEECH_MIN_SNR_DB


def test_read_wav_resamples_to_16k():
    x = speech.read_wav(_wav(np.zeros(48000), 48000))
    assert len(x) == 16000


def test_repair_fixes_malformed_kannada():
    assert speech.repair_word("ಮಾತ್ರರೆೇ") == "ಮಾತ್ರರೆ"
    assert speech.repair_word("ಮೆಟ್ಫಾರ್ಮ್್") == "ಮೆಟ್ಫಾರ್ಮ್"


# ------------------------------------------------------------------ API
@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["MAATUMITRA_SPEECH"] = "off"
    os.environ["MAATUMITRA_DATA_DIR"] = str(tmp_path_factory.mktemp("data"))
    import main
    from fastapi.testclient import TestClient

    return TestClient(main.app)


def test_main_screen_and_status_without_keys(client):
    assert "Start recording a visit" in client.get("/").text  # homepage
    assert 'id="mic"' in client.get("/app").text  # the voice app
    st = client.get("/api/status").json()
    assert st["speech"]["status"] == "error" and len(st["languages"]) == 3


def test_transcribe_says_when_model_not_ready(client):
    r = client.post("/api/transcribe?lang=kn", content=_wav(np.zeros(16000)))
    assert r.status_code == 503 and r.json()["error"] == "speech_not_ready"


def test_visit_needs_roles_and_doctor_checks(client):
    fields = ex.extract("ಅಮಾಕ್ಸಿಸಿಲಿನ್ ಐನೂರು ಮಿಲಿಗ್ರಾಂ ತೆಗೆದುಕೊಂಡಿಲ್ಲ", "kn")["fields"]
    body = {"patient_id": "p1", "lang": "kn", "transcript": "t", "fields": fields}
    assert client.post("/api/visits", json=body).status_code == 403
    v = client.post("/api/visits", json=body, headers={"X-Demo-Role": "worker"}).json()
    assert v["status"] == "draft"
    approve = {"doctor": "Dr. Test", "fields": fields}
    worker = {"X-Demo-Role": "worker"}
    doctor = {"X-Demo-Role": "doctor"}
    assert (
        client.post(f"/api/visits/{v['id']}/approve", json=approve, headers=worker).status_code
        == 403
    )
    assert (
        client.post(f"/api/visits/{v['id']}/approve", json=approve, headers=doctor).status_code
        == 422
    )
    checked = [{**f, "check": "confirmed", "dose": "250 mg"} for f in fields]
    saved = client.post(
        f"/api/visits/{v['id']}/approve",
        json={"doctor": "Dr. Test", "fields": checked},
        headers=doctor,
    ).json()
    assert saved["status"] == "approved" and saved["approved_by"] == "Dr. Test"
    assert saved["audit"][0]["old"] == "500 mg" and saved["audit"][0]["new"] == "250 mg"


def test_doctor_screen_starts_with_demo_records(client):
    visits = client.get("/api/visits", headers={"X-Demo-Role": "doctor"}).json()
    demo = [v for v in visits if v.get("demo")]
    assert len(demo) == 5 and all(v["has_audio"] and v["fields"] for v in demo)
    assert sum(v["status"] == "approved" for v in demo) == 1
    assert any(f["dose_warning"] for v in demo for f in v["fields"])  # the 5000 mg visit
    assert all(f["sentence_en"] for v in demo for f in v["fields"])
    vid = demo[0]["id"]
    audio = client.get(f"/api/visits/{vid}/audio?role=doctor")
    assert audio.status_code == 200 and audio.content.startswith(b"RIFF")


def test_every_language_has_the_new_prompts():
    for lang in ex.LANGS:
        prompts = ex.pack(lang)["prompts"]
        assert prompts["start_visit"] and prompts["mic_silent"]


# ------------------------------------------------------------------ dose safety check
@pytest.mark.parametrize(
    ("text", "warned"),
    [
        ("ಪ್ಯಾರಸಿಟಮಾಲ್ ಐನೂರು ಮಿಲಿಗ್ರಾಂ ತೆಗೆದುಕೊಳ್ಳಿ", False),  # 500 mg: usual
        ("ಪ್ಯಾರಸಿಟಮಾಲ್ ಐದು ಸಾವಿರ ಮಿಲಿಗ್ರಾಂ ತೆಗೆದುಕೊಳ್ಳಿ", True),  # 5000 mg: above daily max
        ("ಅಮಾಕ್ಸಿಸಿಲಿನ್ ಐವತ್ತು ಮಿಲಿಗ್ರಾಂ", True),  # 50 mg: below usual adult dose
    ],
)
def test_unusual_dose_is_flagged_for_checking(text, warned):
    (f,) = ex.extract(text, "kn")["fields"]
    assert bool(f["dose_warning"]) is warned
    assert (f["check"] == "needs_check") is warned


def test_dose_warning_reasons():
    ref = {"range": [500, 1000], "max_daily": 4000, "strengths": [500, 650]}
    assert "maximum" in ex.dose_warning("5000 mg", ref)
    assert "500–1000" in ex.dose_warning("250 mg", ref)
    assert ex.dose_warning("650 mg", ref) is None
    assert ex.dose_warning("10 ml", ref) is None  # only mg doses are checked
    assert ex.dose_warning("500 mg", None) is None


# ------------------------------------------------------------------ play this part
def test_cards_carry_the_time_span_of_their_words():
    words = [
        {"text": "ಜ್ವರ", "confidence": 0.9, "start": 0.4, "end": 0.9},
        {"text": "ಇಲ್ಲ", "confidence": 0.9, "start": 1.0, "end": 1.3},
        {"text": "ಸೆಫಾಜೋಲಿನ್", "confidence": 0.9, "start": 2.0, "end": 2.8},
        {"text": "ಸಾವಿರ", "confidence": 0.9, "start": 2.9, "end": 3.2},
        {"text": "ಮಿಲಿಗ್ರಾಂ", "confidence": 0.9, "start": 3.3, "end": 3.9},
    ]
    out = ex.extract(" ".join(w["text"] for w in words), "kn", words)
    spans = {f["name"]: (f["audio_start"], f["audio_end"]) for f in out["fields"]}
    assert spans["fever"] == (0.4, 1.3)
    assert spans["cefazolin"] == (2.0, 3.9)
    assert "1000 mg" in out["text"]


def test_text_only_input_has_no_time_span():
    (f,) = ex.extract("ಜ್ವರ ಇದೆ", "kn")["fields"]
    assert f["audio_start"] is None and f["audio_end"] is None


def test_joined_words_keep_the_whole_span():
    raw = [speech.Word("ಮಾತ್ರ", 0.9, 1.0, 1.4), speech.Word("ೆ", 0.7, 1.4, 1.6)]
    (w,) = speech.clean_words(raw)
    assert (w.text, w.start, w.end, w.confidence) == ("ಮಾತ್ರೆ", 1.0, 1.6, 0.7)


@pytest.mark.parametrize(
    ("heard", "name"),
    [
        ("ರೋಗಿಯ ಹೆಸರು ರಮೇಶ್", "Ramesh"),
        ("ರೋಗಿಯ ಹೆಸರು ಗಣೇಶ್", "Ganesh"),
        ("ರೋಗಿಯ ಹೆಸರು ಬಸವರಾಜ್", "Basavaraj"),
        ("ರೋಗಿಯ ಹೆಸರೂ ಪ್ರಕಾಶ್", "Prakash"),
        ("ರೋಗಿಯ ಹೆಸರು ನಾಗಲಾಜ್", "Nagaraj"),  # as the recognizer sometimes hears it
        ("ರೋಗಿಯ ಹೆಸರೂ ವೆಂಕಟೇಶ್", "Venkatesh"),
        ("ಲೋಗಿಯ ಹೆಸರು ಪದ್ಮ", "Padma"),
        ("ಸುರೇಶ್", "Suresh"),
    ],
)
def test_demo_patients_are_found_by_name(heard, name):
    from store import PATIENTS

    assert len(PATIENTS) == 12
    assert ex.match_patient(heard, PATIENTS, "kn")["names"]["en"] == name
