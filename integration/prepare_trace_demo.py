"""Create two illustrative real-ASR drafts for screenshots. No approval is sent."""

import argparse
import json
from pathlib import Path

import httpx

from integration.pipeline import write_json
from integration.trace_examples import audio_path, compare_fields, trace
from m5_backend.app.config import load_settings
from m5_backend.app.directory import load_directory
from m7_eval.asr_metrics import utterance_metrics


def main(output: Path):
    settings, directory = load_settings(), load_directory()
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=240) as client:

        def login(key):
            response = client.post(
                "/auth/token",
                json={
                    "username": str(directory.by_key(key).id),
                    "password": settings.mock_login_password,
                },
            )
            response.raise_for_status()
            return {"Authorization": "Bearer " + response.json()["access_token"]}

        physician, other = login("P1"), login("P3")
        patients = client.get("/patients", headers=physician)
        patients.raise_for_status()
        patient = patients.json()[0]["id"]
        rows = []
        for cid in ("m1-a2-004", "m1-b3-000"):
            reference = trace(cid, "beam3", "clean")
            response = client.post(
                "/pipeline/audio",
                params={"patient_id": patient, "synthetic": "true"},
                content=audio_path(cid, "clean").read_bytes(),
                headers=physician,
            )
            response.raise_for_status()
            upload = response.json()
            rid = upload["record_id"]
            record = client.get(f"/records/{rid}", headers=physician)
            record.raise_for_status()
            stored = record.json()
            assert stored["status"] == "draft" and stored["approved_by"] is None
            denied = client.get(f"/records/{rid}", headers=other)
            assert denied.status_code == 404
            blocked = client.post(
                f"/records/{rid}/save",
                headers=physician,
                json={"verdict_id": upload["verdict"]["verdict_id"], "resolutions": []},
            )
            assert blocked.status_code == 409
            result = {
                "label": "Illustrative DEV example, freshly transcribed by the local API; unapproved draft",
                "case_id": cid,
                "record_id": rid,
                "encounter_id": upload["encounter_id"],
                "status": stored["status"],
                "approved_by": stored["approved_by"],
                "reference_text": reference["reference_text"],
                "transcript": upload["transcript"],
                "record": stored["json"],
                "verdict": upload["verdict"]["verdict"],
                "metrics": utterance_metrics(
                    reference["reference_text"], upload["transcript"]["text"]
                ),
                "field_comparison": compare_fields(reference["gold_record"], stored["json"]),
                "other_facility_record_status": denied.status_code,
                "unresolved_save_status": blocked.status_code,
                "saved_benchmark_text_matches": upload["transcript"]["text"]
                == reference["transcript"]["text"],
            }
            write_json(result, output / f"{cid}.json")
            rows.append(
                {
                    key: result[key]
                    for key in (
                        "case_id",
                        "record_id",
                        "status",
                        "other_facility_record_status",
                        "unresolved_save_status",
                        "saved_benchmark_text_matches",
                    )
                }
            )
            print(json.dumps(rows[-1]), flush=True)
        write_json(
            {
                "scope": "Prepared local synthetic drafts for demonstration, not a new benchmark",
                "rows": rows,
            },
            output / "index.json",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    main(parser.parse_args().output_dir)
