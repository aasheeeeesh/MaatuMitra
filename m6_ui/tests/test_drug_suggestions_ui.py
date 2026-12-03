"""Review screen: unconfirmed drug-name suggestions (round v6)."""

import json
from pathlib import Path

import httpx

from m6_ui import gate
from m6_ui.highlight import esc

RID = "5b0c7f46-2d7e-4c5e-9a43-0b6c1d9e8f10"
GOOD = {
    "drug": "paracetamol",
    "status": "unconfirmed suggestion; check the audio",
    "plain_span": {"start": 0, "end": 3, "text": "yaara"},
}


def _gate(status=200, payload=None):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/records/{RID}/drug-suggestions"
        return httpx.Response(status, json=payload if payload is not None else {})

    client = httpx.Client(base_url="http://127.0.0.1:8000", transport=httpx.MockTransport(handler))
    return gate.HttpGate("http://127.0.0.1:8000", client=client)


def test_suggestions_are_fetched_and_malformed_items_dropped():
    g = _gate(payload={"suggestions": [GOOD, {"drug": 3}, "junk", {"drug": "zinc"}]})
    assert g.drug_suggestions(RID) == [GOOD]


def test_refusals_and_errors_show_no_suggestions():
    assert _gate(status=403, payload={"error": "forbidden"}).drug_suggestions(RID) == []
    assert _gate(status=404).drug_suggestions(RID) == []


def test_i18n_has_the_suggestion_texts_in_both_languages():
    for lang in ("en", "kn"):
        d = json.loads(
            (Path(__file__).resolve().parents[1] / "i18n" / f"{lang}.json").read_text(
                encoding="utf-8"
            )
        )
        for key in ("suggest.title", "suggest.note", "suggest.item", "suggest.no_span"):
            assert d[key].strip()
        assert "{drug}" in d["suggest.item"] and "{text}" in d["suggest.item"]


def test_suggestion_text_is_escaped_and_bidi_neutralised():
    shown = esc("possible: ‮zinc <b>")
    assert "‮" not in shown and "<b>" not in shown
