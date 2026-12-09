"""SQLite storage for synthetic demo patients and visit drafts (one file, created on start)."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

PATIENTS = [  # synthetic demo people only
    {"id": "p1", "age": 34, "village": "Hosahalli",
     "names": {"en": "Lakshmi", "kn": "ಲಕ್ಷ್ಮಿ", "hi": "लक्ष्मी", "ta": "லட்சுமி"}},
    {"id": "p2", "age": 6, "village": "Kodihalli",
     "names": {"en": "Ravi", "kn": "ರವಿ", "hi": "रवि", "ta": "ரவி"}},
    {"id": "p3", "age": 52, "village": "Hirekere",
     "names": {"en": "Fatima", "kn": "ಫಾತಿಮಾ", "hi": "फ़ातिमा", "ta": "பாத்திமா"}},
    {"id": "p4", "age": 41, "village": "Doddaballapur",
     "names": {"en": "Suresh", "kn": "ಸುರೇಶ್", "hi": "सुरेश", "ta": "சுரேஷ்"}},
    {"id": "p5", "age": 27, "village": "Chikkahalli",
     "names": {"en": "Meena", "kn": "ಮೀನಾ", "hi": "मीना", "ta": "மீனா"}},
    {"id": "p6", "age": 45, "village": "Malur",
     "names": {"en": "Ramesh", "kn": "ರಮೇಶ್", "hi": "रमेश", "ta": "ரமேஷ்"}},
    {"id": "p7", "age": 8, "village": "Kolar",
     "names": {"en": "Ganesh", "kn": "ಗಣೇಶ್", "hi": "गणेश", "ta": "கணேஷ்"}},
    {"id": "p8", "age": 60, "village": "Hubballi",
     "names": {"en": "Basavaraj", "kn": "ಬಸವರಾಜ್", "hi": "बसवराज", "ta": "பசவராஜ்"}},
    {"id": "p9", "age": 38, "village": "Tumakuru",
     "names": {"en": "Prakash", "kn": "ಪ್ರಕಾಶ್", "hi": "प्रकाश", "ta": "பிரகாஷ்"}},
    {"id": "p10", "age": 55, "village": "Mandya",
     "names": {"en": "Nagaraj", "kn": "ನಾಗರಾಜ್", "hi": "नागराज", "ta": "நாகராஜ்"}},
    {"id": "p11", "age": 29, "village": "Chikkaballapur",
     "names": {"en": "Venkatesh", "kn": "ವೆಂಕಟೇಶ್", "hi": "वेंकटेश", "ta": "வெங்கடேஷ்"}},
    {"id": "p12", "age": 47, "village": "Hassan",
     "names": {"en": "Padma", "kn": "ಪದ್ಮಾ", "hi": "पद्मा", "ta": "பத்மா"}},
]  # fmt: skip


class Store:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.audio_dir = data_dir / "audio"
        self.audio_dir.mkdir(exist_ok=True)
        self.db = sqlite3.connect(data_dir / "maatumitra.db", check_same_thread=False)
        self.lock = threading.Lock()
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS visits (id TEXT PRIMARY KEY, created REAL, body TEXT)"
        )
        self.db.commit()

    def patients(self) -> list[dict]:
        return PATIENTS

    def patient(self, pid: str) -> dict | None:
        return next((p for p in PATIENTS if p["id"] == pid), None)

    def create_visit(self, body: dict) -> dict:
        visit = {
            "id": uuid.uuid4().hex[:12],
            "created": time.time(),
            "status": "draft",
            "approved_by": None,
            "approved_at": None,
            "audit": [],
            "has_audio": False,
            **body,
        }
        with self.lock:
            self.db.execute(
                "INSERT INTO visits VALUES (?, ?, ?)",
                (visit["id"], visit["created"], json.dumps(visit, ensure_ascii=False)),
            )
            self.db.commit()
        return visit

    def save(self, visit: dict) -> None:
        with self.lock:
            self.db.execute(
                "UPDATE visits SET body = ? WHERE id = ?",
                (json.dumps(visit, ensure_ascii=False), visit["id"]),
            )
            self.db.commit()

    def attach_draft_audio(self, vid: str, audio: bytes) -> bool:
        with self.lock, self.db:
            row = self.db.execute(
                "UPDATE visits SET body=json_set(body, '$.has_audio', json('true')) "
                "WHERE id=? AND json_extract(body, '$.status')='draft'",
                (vid,),
            )
            if row.rowcount != 1:
                return False
            path = self.audio_path(vid)
            staging = path.with_suffix(".wav.part")
            staging.write_bytes(audio)
            staging.replace(path)
            return True

    def approve_draft(self, visit: dict) -> bool:
        """Only the first doctor review may finalize a draft."""
        with self.lock:
            updated = self.db.execute(
                "UPDATE visits SET body = json_set(?, '$.has_audio', json(CASE WHEN json_extract(body, '$.has_audio') THEN 'true' ELSE 'false' END)) WHERE id = ? AND json_extract(body, '$.status') = 'draft' ",
                (json.dumps(visit, ensure_ascii=False), visit["id"]),
            )
            self.db.commit()
            return updated.rowcount == 1

    def visit(self, vid: str) -> dict | None:
        row = self.db.execute("SELECT body FROM visits WHERE id = ?", (vid,)).fetchone()
        return json.loads(row[0]) if row else None

    def visits(self) -> list[dict]:
        rows = self.db.execute("SELECT body FROM visits ORDER BY created DESC").fetchall()
        return [json.loads(r[0]) for r in rows]

    def audio_path(self, vid: str) -> Path:
        return self.audio_dir / f"{vid}.wav"
