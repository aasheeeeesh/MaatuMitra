"""Real live UI + backend permission views. Only synthetic seeded data is used."""

import os
import uuid
from pathlib import Path

import httpx
import psycopg
import pytest
from streamlit.testing.v1 import AppTest

from m5_backend.app.config import load_settings
from m5_backend.app.directory import load_directory

ROOT = Path(__file__).resolve().parents[2]
BASE = os.environ.get("M6_TEST_API_URL", "http://127.0.0.1:8000")


@pytest.fixture
def live_ui(monkeypatch):
    try:
        ready = httpx.get(BASE + "/auth/token", timeout=2).status_code == 405
    except httpx.HTTPError:
        ready = False
    if not ready:
        pytest.skip("live API unavailable")
    monkeypatch.setenv("MODE", "live")
    monkeypatch.setenv("API_URL", BASE)

    def login(key):
        app = AppTest.from_file(str(ROOT / "m6_ui/app.py"), default_timeout=90).run()
        app.session_state["lang"] = "en"
        app.run()
        app.selectbox(key="demo_account").select(key).run()
        app.text_input(key="login_password").set_value(load_settings().mock_login_password)
        app.button(key="login_submit").click().run()
        assert not app.exception
        return app

    return login


def test_researcher_sees_pseudonymous_consented_view_without_record_browser(live_ui):
    app = live_ui("R1")
    assert app.session_state["gate"].role == "researcher"
    assert len(app.dataframe) == 1
    columns = set(app.dataframe[0].value.columns)
    assert "pseudonym" in columns and "medications" in columns
    assert not columns & {"id", "patient_id", "name_synthetic", "audio", "transcript"}
    assert not [w for w in app.text_input if w.key == "live_record_id"]


def test_pharmacist_activates_patient_and_clears_view_after_failed_switch(live_ui):
    settings = load_settings()
    with psycopg.connect(settings.conninfo("owner")) as connection:
        connection.execute("SET LOCAL ROLE maint_role")
        patient_id = connection.execute(
            "SELECT patient_id FROM clinic.medication_orders WHERE facility_id=%s "
            "AND status='ready_to_dispense' LIMIT 1",
            (load_directory().by_key("Ph1").facility_id,),
        ).fetchone()[0]
    app = live_ui("Ph1")
    assert app.session_state["gate"].role == "pharmacist"
    app.text_input(key="pharm_patient_input").set_value(str(patient_id)).run()
    app.button(key="pharm_activate").click().run()
    assert len(app.dataframe) == 1
    columns = set(app.dataframe[0].value.columns)
    assert "drug" in columns and "patient_ref" in columns
    assert not columns & {"name_synthetic", "symptoms", "transcript", "patient_id"}
    app.text_input(key="pharm_patient_input").set_value(str(uuid.uuid4())).run()
    app.button(key="pharm_activate").click().run()
    assert app.session_state["pharm_active_patient"] is None
    assert len(app.dataframe) == 0
    app.button(key="logout").click().run()
    assert not app.session_state["gate"].logged_in
