"""The main live review supports comparison while retaining its approval boundary."""

import copy
import json

import httpx
from streamlit.testing.v1 import AppTest

from m6_ui import gate, i18n
from m6_ui.tests import fake_m5 as fm
from m6_ui.tests.helpers import APP, fixture_triplet


class ComparisonM5(fm.FakeM5):
    def __init__(self):
        super().__init__()
        self.transcript = fixture_triplet("rec-fx-pharm-003-asr")[2]
        self.comparison_status = 200
        self.references = []

    def handle(self, request):
        path = f"/records/{fm.RECORD_ID}/transcript"
        if request.url.path == path:
            return httpx.Response(200, json=self.transcript)
        if request.url.path == path + "/compare":
            reference = json.loads(request.content)["reference_text"]
            self.references.append(reference)
            if self.comparison_status != 200:
                return httpx.Response(self.comparison_status, json={"error": "invalid request"})
            assert reference == self.transcript["text"]
            return httpx.Response(
                200,
                json={
                    "record_id": fm.RECORD_ID,
                    "reference_source": "user_supplied",
                    "reference_text": reference,
                    "recognized_text": self.transcript["text"],
                    "metrics": {
                        "cer": 0.0,
                        "wer": 0.0,
                        "char_edits": 0,
                        "ref_chars": len(reference),
                    },
                },
            )
        return super().handle(request)


def start(monkeypatch):
    monkeypatch.setenv("MODE", "live")
    service = ComparisonM5()
    client = gate.HttpGate("http://127.0.0.1:8000", client=service.client())
    assert client.login(fm.PHYS, fm.PASSWORD).ok
    app = AppTest.from_file(str(APP), default_timeout=90)
    app.session_state["lang"] = "en"
    app.session_state["gate"] = client
    app.session_state["record_id"] = fm.RECORD_ID
    app.session_state["page"] = "review"
    app.run()
    assert not app.exception
    return app, service


def submit(app):
    next(b for b in app.button if b.label == i18n.t("compare.button", "en")).click().run()
    assert not app.exception


def test_main_live_review_compares_without_changing_or_approving_record(monkeypatch):
    app, service = start(monkeypatch)
    before = copy.deepcopy(service.record)
    app.text_area(key=f"compare_ref_{fm.RECORD_ID}").set_value(service.transcript["text"])
    submit(app)
    assert service.references == [service.transcript["text"]]
    assert [m.value for m in app.metric][:2] == ["0.0%", "0.0%"]
    assert service.record == before
    assert not service.save_bodies and app.button(key="approve").disabled
    assert app.code[0].value.strip()


def test_failed_comparison_clears_old_score_and_logout_clears_reference(monkeypatch):
    app, service = start(monkeypatch)
    key = f"compare_ref_{fm.RECORD_ID}"
    app.text_area(key=key).set_value(service.transcript["text"])
    submit(app)
    assert len(app.metric) == 3
    service.comparison_status = 422
    app.text_area(key=key).set_value(" ")
    submit(app)
    assert app.error and len(app.metric) == 0
    app.button(key="logout").click().run()
    assert not app.exception
    assert key not in app.session_state
    assert app.session_state["work"] == {}
