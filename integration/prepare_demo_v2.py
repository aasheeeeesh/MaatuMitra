"""Prepare an actual local ASR draft for the class demo. Never clinically approve it."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import httpx
import psycopg

from m5_backend.app.config import load_settings
from m5_backend.app.directory import load_directory

ROOT = Path(__file__).resolve().parents[1]


def main(output: Path):
    settings, directory = load_settings(), load_directory()
    # Chosen from DEV for a field/evidence demonstration, not a random accuracy sample.
    source = ROOT / "data/audio/tts/dev/mms_kan_base/clean/m1-c4-001.wav"
    output.mkdir(parents=True, exist_ok=True)
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=240) as client:
        tokens = {}

        def headers(key):
            if key not in tokens:
                response = client.post(
                    "/auth/token",
                    json={
                        "username": str(directory.by_key(key).id),
                        "password": settings.mock_login_password,
                    },
                )
                response.raise_for_status()
                tokens[key] = response.json()["access_token"]
            return {"Authorization": "Bearer " + tokens[key]}

        patients = client.get("/patients", headers=headers("P1"))
        patients.raise_for_status()
        pid = patients.json()[0]["id"]
        response = client.post(
            "/pipeline/audio",
            params={"patient_id": pid, "synthetic": "true"},
            content=source.read_bytes(),
            headers=headers("P1"),
        )
        response.raise_for_status()
        created = response.json()
        rid, eid = created["record_id"], created["encounter_id"]
        stored = client.get(f"/records/{rid}", headers=headers("P1")).json()
        assert stored["status"] == "draft" and stored["approved_by"] is None
        field_counts = {k: len(stored["json"][k]) for k in ("symptoms", "medications", "advice")}
        assert sum(field_counts.values()) > 0, "Choose a DEV demo with an observable evidence field"
        flags = created["verdict"]["verdict"]["checks"]
        assert any(c["reason"].startswith("manual_audio_review_required:") for c in flags)
        denied_save = client.post(
            f"/records/{rid}/save",
            headers=headers("P1"),
            json={
                "verdict_id": created["verdict"]["verdict_id"],
                "resolutions": [],
            },
        )
        assert denied_save.status_code == 409
        denied = {
            name: client.get(path, headers=headers("P3")).status_code
            for name, path in {
                "record": f"/records/{rid}",
                "transcript": f"/records/{rid}/transcript",
                "audio": f"/encounters/{eid}/audio",
            }.items()
        }
        assert set(denied.values()) == {404}
        research = client.get("/research/encounters", headers=headers("R1"))
        research.raise_for_status()
        with psycopg.connect(settings.conninfo("owner")) as connection:
            connection.execute("SET LOCAL ROLE maint_role")
            pharmacy_patient = connection.execute(
                "SELECT patient_id FROM clinic.medication_orders WHERE facility_id=%s "
                "AND status='ready_to_dispense' LIMIT 1",
                (directory.by_key("Ph1").facility_id,),
            ).fetchone()[0]
        pharmacy = client.post(
            "/pharmacist/active-patient",
            headers=headers("Ph1"),
            json={
                "patient_id": str(pharmacy_patient),
            },
        )
        pharmacy.raise_for_status()
        orders = client.get("/pharmacist/orders", headers=headers("Ph1"))
        orders.raise_for_status()
        result = {
            "label": "Actual local model + database demonstration; draft remains unapproved, no native or clinical validation",
            "selection": "DEV example chosen to show extracted evidence; not a random or representative accuracy sample",
            "ui": "http://127.0.0.1:8501",
            "account": "P1",
            "denied_account": "P3",
            "record_id": rid,
            "encounter_id": eid,
            "patient_id": pid,
            "source": source.relative_to(ROOT).as_posix(),
            "status": stored["status"],
            "extracted_items": field_counts,
            "approved_by": stored["approved_by"],
            "model": created["transcript"]["model"],
            "latency_ms": created["transcript"]["latency_ms"],
            "output_words": len(created["transcript"]["words"]),
            "timed_output_words": sum(
                w["start"] is not None for w in created["transcript"]["words"]
            ),
            "mandatory_audio_review_flag": True,
            "unresolved_save_status": denied_save.status_code,
            "other_facility_denials": denied,
            "pharmacist_account": "Ph1",
            "pharmacist_active_patient_id": str(pharmacy_patient),
            "pharmacist_order_columns": list(orders.json()[0]) if orders.json() else [],
            "research_account": "R1",
            "research_rows": len(research.json()),
            "research_columns": list(research.json()[0]) if research.json() else [],
        }
    (output / "MaatuMitra-v2-demo-result.json").write_text(json.dumps(result, indent=2) + "\n")
    shutil.copyfile(source, output / "MaatuMitra-v2-demo-synthetic.wav")
    print(json.dumps(result))  # IDs and aggregate synthetic evidence only, never login secrets.


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    main(parser.parse_args().output_dir)
