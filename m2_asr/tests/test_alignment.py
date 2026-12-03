from contracts.validate import validate_doc
from m2_asr.asr.alignment import align_words
from m2_asr.asr.base import build_transcript


def transcript(text):
    return build_transcript("alignment-dev", "template_text", "fixture", "v1", text, 1, 3, "test")


def test_kannada_split_word_maps_to_exact_stored_word():
    doc = transcript("ಜ್ವರ ಇಲ್ಲ.")
    align_words(
        doc,
        [
            {"word": " ಜ್ವರ", "start": 0.1, "end": 0.5, "probability": 0.9},
            {"word": " ಇ", "start": 0.6, "end": 0.7, "probability": 0.8},
            {"word": "ಲ್ಲ.", "start": 0.7, "end": 1.0, "probability": 0.7},
        ],
    )
    assert doc["words"][1]["start"] == 0.6 and doc["words"][1]["end"] == 1.0
    assert doc["words"][1]["conf"] == 0.7
    assert validate_doc("transcript.v1", doc) == []


def test_unmatched_or_partially_covered_word_stays_unknown():
    doc = transcript("amoxicillin 500 mg")
    align_words(doc, [{"word": "amox", "start": 0, "end": 0.2, "probability": 0.9}])
    assert doc["words"][0]["start"] is None and doc["words"][0]["conf"] is None


def test_repeated_words_keep_separate_times_and_bad_confidence_is_unknown():
    doc = transcript("no no")
    align_words(
        doc,
        [
            {"word": "no", "start": 0, "end": 0.2, "probability": float("nan")},
            {"word": " no", "start": 0.3, "end": 0.5, "probability": 0.8},
        ],
    )
    assert [w["start"] for w in doc["words"]] == [0, 0.3]
    assert doc["words"][0]["conf"] is None
    assert validate_doc("transcript.v1", doc) == []
