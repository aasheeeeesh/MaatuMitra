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
    assert st["speech"]["status"] == "error" and [lang["lang"] for lang in st["languages"]] == [
        "kn"
    ]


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


def test_medicine_candidate_requires_explicit_review_and_preserves_audio(client):
    headers = {"X-Demo-Role": "doctor"}
    candidate = {
        "drug": "paracetamol",
        "heard": "ಯಾರಸಿಟಮಾ",
        "source": "acoustic_vocabulary",
        "audio_start": 1.3,
        "audio_end": 2.4,
    }
    result = client.post(
        "/api/extract", json={"lang": "kn", "text": "ಯಾರಸಿಟಮಾ", "medicine_candidates": [candidate]}
    ).json()
    assert result["fields"] == []
    assert result["suggestions"] == [candidate]
    draft = client.post(
        "/api/visits",
        headers={"X-Demo-Role": "worker"},
        json={
            "patient_id": "p1",
            "lang": "kn",
            "transcript": "ಯಾರಸಿಟಮಾ",
            "fields": [],
            "suggestions": result["suggestions"],
        },
    ).json()
    endpoint = f"/api/visits/{draft['id']}/approve"
    base = {"doctor": "Synthetic test", "fields": []}
    assert client.post(endpoint, headers=headers, json=base).status_code == 422
    field = {
        "id": "review-drug-0",
        "name": "paracetamol",
        "type": "medicine",
        "status": "mentioned",
        "review_suggestion": 0,
        "check": "confirmed",
        "dose": None,
    }
    assert (
        client.post(
            endpoint, headers=headers, json={**base, "fields": [{**field, "name": "zinc"}]}
        ).status_code
        == 422
    )
    saved = client.post(endpoint, headers=headers, json={**base, "fields": [field]}).json()
    assert saved["fields"][0]["evidence"] == candidate["heard"]
    assert saved["fields"][0]["audio_start"] == 1.3
    assert saved["fields"][0]["dose"] is None
    assert saved["transcript"] == "ಯಾರಸಿಟಮಾ"
    assert saved["status"] == "approved"
    assert (
        client.post(
            f"/api/visits/{draft['id']}/audio",
            headers={"X-Demo-Role": "worker"},
            content=b"RIFFtest",
        ).status_code
        == 409
    )
    assert (
        client.post(endpoint, headers=headers, json={**base, "fields": [field]}).status_code == 409
    )


def test_medicine_context_requires_a_time_anchored_word():
    from medicine_context import aligned_proposals, span_proposals

    word = speech.Word("ಪ್ಯಾರಸಿಟಮಾಲ್", 0.5, 1, 5)
    other = speech.Word("ಪ್ಯಾರಸಿಟಮಾಲ್", 0.5, 20, 25)
    assert aligned_proposals([word], [other], 0.08) == []
    assert span_proposals([]) == []


def test_proposed_reading_preserves_critical_words_and_raw_speech():
    from medicine_agreement import normalized_reading

    def normalized(span):
        words = [{"text": span, "start": 0.8, "end": 1.65}]
        source = {"drug": "paracetamol", "heard": span, "audio_start": 0.8, "audio_end": 1.65}
        candidates = [
            {**source, "source": method} for method in ("acoustic_vocabulary", "spoken_form")
        ]
        reading = normalized_reading(words, candidates, ex.pack("kn"), ex.norm, ex._is_negation)
        assert words[0]["text"] == span
        return reading

    drug = next(d for d in ex.pack("kn")["drugs"] if d["id"] == "paracetamol")
    assert normalized("ಯಾರಸಿಟಮಾ") == drug["names"][1]
    for critical in ("ಇಲ್ಲ", "100", "ಎರಡು", "mg"):
        assert normalized(critical) == critical


def test_prefill_and_explicit_rejection(client):
    word = "ಯಾರಸಿಟಮಾ"
    candidate = dict(drug="paracetamol", heard=word, audio_start=1.0, audio_end=1.8)
    body = dict(
        lang="kn",
        text=word,
        words=[dict(text=word, start=1.0, end=1.8)],
        medicine_candidates=[
            dict(candidate, source=s) for s in ("spoken_form", "acoustic_vocabulary")
        ],
    )
    result = client.post("/api/extract", json=body).json()
    (field,) = result["fields"]
    assert not result["suggestions"]
    assert (field["name"], field["status"], field["dose"], field["days"], field["check"]) == (
        "paracetamol",
        "mentioned",
        None,
        None,
        "needs_check",
    )
    doctor = {"X-Demo-Role": "doctor"}
    v = client.post(
        "/api/visits",
        headers={"X-Demo-Role": "worker"},
        json=dict(patient_id="p1", lang="kn", transcript=word, fields=[field]),
    ).json()
    url = f"/api/visits/{v['id']}/approve"
    empty = dict(doctor="Reviewer", fields=[])
    assert client.post(url, headers=doctor, json=empty).status_code == 422
    assert client.post(url, headers=doctor, json=dict(empty, fields=[field])).status_code == 422
    assert (
        client.post(
            url,
            headers=doctor,
            json=dict(
                empty, fields=[dict(field, check="confirmed")], rejected_prefills=[field["id"]]
            ),
        ).status_code
        == 422
    )
    removed = client.post(
        url, headers=doctor, json=dict(empty, rejected_prefills=[field["id"]])
    ).json()
    assert removed["fields"] == [] and removed["audit"][0]["what"] == "rejected_prefill"
    assert removed["audit"][0]["evidence"] == word
    for invalid in (
        dict(body, words=[]),
        dict(body, text="other"),
        dict(
            body,
            medicine_candidates=body["medicine_candidates"]
            + [dict(candidate, drug="zinc", source="spoken_form")],
        ),
    ):
        assert not client.post("/api/extract", json=invalid).json()["fields"]


def test_excerpt_requires_one_matching_drug_and_preserves_uncertainty():
    from medicine_relisten import check_audio

    class Decoder:
        def __init__(self, text):
            self.text = text

        def recognize(self, samples, sample_rate):
            assert sample_rate == 16000 and len(samples) == 20800
            return self.text

    candidate = dict(drug="paracetamol", heard="ಯಾರಸಿಟಮಾ", audio_start=1.0, audio_end=1.8)
    raw = dict(words=[dict(text=candidate["heard"], start=1.0, end=1.8)], medicine_candidates=[])
    names = {d["id"]: d["names"][1] for d in ex.pack("kn")["drugs"]}
    for transcript, expected in [
        (names["paracetamol"], True),
        (names["zinc"], False),
        ("", False),
        (names["paracetamol"] + " " + names["zinc"], False),
    ]:
        out = dict(fields=[], suggestions=[candidate])
        trace = check_audio(out, raw, np.zeros(48000, dtype=np.float32), Decoder(transcript))
        assert trace[0]["promoted"] is expected
        assert bool(out["fields"]) is expected
        if expected:
            assert out["fields"][0]["second_transcript"] == transcript
            assert out["fields"][0]["status"] == "mentioned" and out["fields"][0]["dose"] is None
        else:
            assert out["suggestions"] == [candidate]


# ------------------------------------------------------------------ compound vs single drug
AMOXI_WORDS = [
    dict(text="ಅಮಾಕ್ಸಿ", start=0.24, end=0.9, confidence=0.9),
    dict(text="ಕ್ಯಾ", start=0.9, end=1.83, confidence=0.7),
    dict(text="ಎಲ್ಲಾ", start=1.9, end=2.3, confidence=0.9),
    dict(text="ಮುಗಿಸಿದಯ", start=2.3, end=3.0, confidence=0.9),
]


SINGLE_WORDS = [
    dict(text="ಅಮಾಕ್ಸಿಸಿಲಿನ್", start=0.24, end=1.2, confidence=0.9),
    dict(text="ಎಲ್ಲಾ", start=1.3, end=1.7, confidence=0.9),
    dict(text="ಮುಗಿಸಿದಯ", start=1.7, end=2.4, confidence=0.9),
]


def _amoxi(client, candidates, words=AMOXI_WORDS):
    text = " ".join(w["text"] for w in words)
    return client.post(
        "/api/extract",
        json={"lang": "kn", "text": text, "words": words, "medicine_candidates": candidates},
    ).json()


def test_combination_heard_on_same_words_is_a_choice_not_a_prefill(client):
    clav = dict(
        drug="amoxicillin-clavulanate",
        heard="ಅಮಾಕ್ಸಿ ಕ್ಯಾ",
        source="acoustic_vocabulary",
        audio_start=0.24,
        audio_end=1.83,
    )
    out = _amoxi(client, [clav])
    assert not [f for f in out["fields"] if f["type"] == "medicine"]
    (s,) = out["suggestions"]
    assert s["drug"] == "amoxicillin-clavulanate"
    assert s["alternatives"] == ["amoxicillin-clavulanate", "amoxicillin"]
    assert s["rule_reading"]["drug"] == "amoxicillin" and s["rule_reading"]["heard"] == "ಅಮಾಕ್ಸಿ"


def test_single_drug_stays_a_field_without_a_competing_combination(client):
    out = _amoxi(client, [], SINGLE_WORDS)
    (f,) = [f for f in out["fields"] if f["type"] == "medicine"]
    assert f["name"] == "amoxicillin" and f["name_heard"] == "ಅಮಾಕ್ಸಿಸಿಲಿನ್"
    assert not out["suggestions"] or all("alternatives" not in s for s in out["suggestions"])


def test_combination_elsewhere_in_the_visit_does_not_remove_the_single_drug(client):
    words = [*SINGLE_WORDS, dict(text="ಅಮಾಕ್ಸಿಕ್ಲಾವ್", start=6.0, end=7.0, confidence=0.6)]
    far = dict(
        drug="amoxicillin-clavulanate",
        heard="ಅಮಾಕ್ಸಿಕ್ಲಾವ್",
        source="acoustic_vocabulary",
        audio_start=6.0,
        audio_end=7.0,
    )
    out = _amoxi(client, [far], words)
    names = {f["name"] for f in out["fields"] if f["type"] == "medicine"}
    assert "amoxicillin" in names


def test_part_of_only_matches_named_components():
    from medicine_agreement import part_of

    assert part_of("amoxicillin", "amoxicillin-clavulanate")
    assert not part_of("amoxicillin", "amoxicillin")
    assert not part_of("iron", "paracetamol")


def _visit(client, fields, suggestions=(), changes=()):
    return client.post(
        "/api/visits",
        headers={"X-Demo-Role": "worker"},
        json=dict(
            patient_id="p1",
            lang="kn",
            transcript="ಅಮಾಕ್ಸಿ ಕ್ಯಾ",
            fields=list(fields),
            suggestions=list(suggestions),
            worker_changes=list(changes),
        ),
    ).json()


def test_doctor_can_pick_either_competing_name_and_sees_worker_changes(client):
    sug = dict(
        drug="amoxicillin-clavulanate",
        heard="ಅಮಾಕ್ಸಿ ಕ್ಯಾ",
        source="acoustic_vocabulary",
        audio_start=0.2,
        audio_end=1.8,
        alternatives=["amoxicillin-clavulanate", "amoxicillin"],
        worker_unclear=True,
    )
    change = dict(what="suggestion_unclear", heard="ಅಮಾಕ್ಸಿ ಕ್ಯಾ", proposed=sug["drug"])
    v = _visit(client, [], [sug], [change])
    assert client.get(f"/api/visits/{v['id']}", headers={"X-Demo-Role": "doctor"}).json()[
        "worker_changes"
    ] == [change]
    chosen = dict(
        id="review-drug-0", type="medicine", name="amoxicillin", status="not_taken",
        review_suggestion=0, check="confirmed", dose=None, days=None,
    )  # fmt: skip
    ok = client.post(
        f"/api/visits/{v['id']}/approve",
        headers={"X-Demo-Role": "doctor"},
        json=dict(doctor="Dr. Test", fields=[chosen]),
    )
    assert ok.status_code == 200 and ok.json()["fields"][0]["name"] == "amoxicillin"
    v2 = _visit(client, [], [sug])
    bad = client.post(
        f"/api/visits/{v2['id']}/approve",
        headers={"X-Demo-Role": "doctor"},
        json=dict(doctor="Dr. Test", fields=[{**chosen, "name": "azithromycin"}]),
    )
    assert bad.status_code == 422


def test_doctor_can_reject_a_medicine_the_worker_added(client):
    added = dict(
        id="worker-add-0", type="medicine", name="paracetamol", status="taken", dose=None,
        days=None, evidence="(added by the worker)", audio_start=None, audio_end=None,
        critical=True, check="worker_typed", origin="worker_added",
    )  # fmt: skip
    v = _visit(client, [added])
    r = client.post(
        f"/api/visits/{v['id']}/approve",
        headers={"X-Demo-Role": "doctor"},
        json=dict(doctor="Dr. Test", fields=[], rejected_prefills=["worker-add-0"]),
    )
    assert r.status_code == 200 and r.json()["audit"][0]["what"] == "rejected_prefill"


def test_pack_lists_the_formulary_for_corrections(client):
    drugs = client.get("/api/packs/kn").json()["drugs"]
    assert len(drugs) == 34 and {"id", "local", "antibiotic"} <= set(drugs[0])


# ------------------------------------------------------------------ manual vs assisted study
def test_study_plan_counterbalances_and_never_repeats_a_conversation(client):
    import study

    seen = {}
    for n in range(1, 9):
        plan = client.get(f"/api/study/plan/P{n:02d}").json()
        scored = [t for t in plan if not t["practice"]]
        assert len(scored) == 6 and len({t["visit_id"] for t in scored}) == 6
        assert plan[0]["mode"] == ("manual" if n % 2 else "assisted")
        for mode in study.MODES:  # one visit of each matched pair per mode
            assert len({t["pair"] for t in scored if t["mode"] == mode}) == 3
        seen[n] = {t["visit_id"]: t["mode"] for t in scored}
    assert seen[1] != seen[3] and seen[1] == seen[5]  # visit-to-mode assignment flips
    assert client.get("/api/study/plan/Ramesh").status_code == 422


def test_study_check_is_the_same_rule_for_both_modes(client):
    key = dict(visit_id="m1-c3-007")
    right = [dict(drug="amoxicillin-clavulanate", not_taken=True)]
    assert client.post("/api/study/check", json={**key, "meds": right}).json()["correct"]
    wrong = client.post(
        "/api/study/check", json={**key, "meds": [dict(drug="amoxicillin", not_taken=True)]}
    ).json()
    assert (wrong["correct"], wrong["missed"], wrong["wrong_names"]) == (False, 1, 1)
    dose = dict(visit_id="m1-h6-001")
    ok = [dict(drug="erythromycin", dose_value="1", dose_unit="tablet")]
    assert client.post("/api/study/check", json={**dose, "meds": ok}).json()["correct"]
    bad = client.post(
        "/api/study/check", json={**dose, "meds": [{**ok[0], "dose_unit": "mg"}]}
    ).json()
    assert bad["dose_errors"] == 1 and "key" not in bad


def test_study_observation_is_saved_and_exported(client):
    plan = client.get("/api/study/plan/P02").json()
    t = plan[1]
    rows = [dict(drug="nothing-here")]
    obs = dict(
        participant="P02", role="teammate", task=t["task"], mode=t["mode"],
        visit_id=t["visit_id"], practice=False, outcome="incomplete", seconds_to_correct=None,
        seconds_total=12.5, checks=3, final_rows=rows,
    )  # fmt: skip
    assert client.post("/api/study/observations", json=obs).status_code == 200
    assert (
        client.post("/api/study/observations", json={**obs, "outcome": "correct"}).status_code
        == 422
    )
    assert client.post("/api/study/observations", json={**obs, "mode": "x"}).status_code == 422
    csv_text = client.get("/api/study/observations.csv").text
    assert "P02" in csv_text and "wrong_medicines_accepted" in csv_text.splitlines()[0]


def test_shortened_name_completed_by_the_next_word_is_held_back_without_acoustic_help(client):
    out = _amoxi(client, [])  # ಅಮಾಕ್ಸಿ ಕ್ಯಾ, and no acoustic candidate at all
    assert not [f for f in out["fields"] if f["type"] == "medicine"]
    (s,) = [s for s in out["suggestions"] if s.get("alternatives")]
    assert s["alternatives"] == ["amoxicillin-clavulanate", "amoxicillin"]
    assert s["heard"] == "ಅಮಾಕ್ಸಿ ಕ್ಯಾ" and s["source"] == "shortened_name"


def test_shortened_single_name_followed_by_an_ordinary_word_stays_a_field(client):
    words = [
        dict(text="ಅಮಾಕ್ಸಿ", start=0.2, end=0.9, confidence=0.9),
        dict(text="ಕೊಡಿ", start=0.9, end=1.4, confidence=0.9),
    ]
    out = _amoxi(client, [], words)
    assert [f["name"] for f in out["fields"] if f["type"] == "medicine"] == ["amoxicillin"]
