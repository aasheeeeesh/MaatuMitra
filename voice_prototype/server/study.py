"""Manual entry vs voice-assisted review: a small local comparison with people.

Rules frozen on 10 December 2026, before any participant session (see study kit PROTOCOL.md):
- Each participant gets one practice visit per mode, then three scored visits per mode.
- Visits come in three matched pairs (same template family, same number of medicines).
  One visit of each pair goes to each mode, so nobody hears the same conversation twice.
- Odd participant numbers start with manual entry, even numbers with assisted review.
  Which visit of a pair goes to which mode flips every two participants.
- A draft is correct when its medicine names equal the key exactly, each "not taken"
  matches the key's negation, and each dose (value and unit) matches when the key has one.
  The same check scores both modes. The key never leaves the server.
"""

import csv
import io
import json
import re
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
VISITS = json.loads((HERE / "study_visits.json").read_text("utf-8"))["visits"]
BY_ID = {v["id"]: v for v in VISITS}
MODES = ("manual", "assisted")
ROLES = {
    "teammate": "Team member (navigation only)",
    "kannada_speaker": "Kannada speaker (not a health worker)",
    "asha_worker": "ASHA worker",
    "nurse_or_doctor": "Nurse or doctor",
    "other": "Other",
}
MAX_CHECKS = 3
PARTICIPANT = re.compile(r"^P(\d{2,3})$")


class Med(BaseModel):
    drug: str = ""
    not_taken: bool = False
    dose_value: str | None = None
    dose_unit: str | None = None
    whose: str | None = None


class CheckIn(BaseModel):
    visit_id: str
    meds: list[Med]


class Observation(BaseModel):
    participant: str
    role: str
    task: int
    mode: str
    visit_id: str
    practice: bool
    outcome: str  # correct | incomplete
    seconds_to_correct: float | None
    seconds_total: float
    checks: int
    first_check: dict | None = None
    final_check: dict | None = None
    starting_rows: list[dict] = []
    final_rows: list[dict] = []
    edits: dict = {}
    events: list[dict] = []
    facilitator_note: str = ""


def plan(participant: str) -> list[dict]:
    m = PARTICIPANT.match(participant)
    if not m:
        raise HTTPException(422, "Use an anonymous participant ID such as P01")
    n = int(m.group(1))
    first, second = ("manual", "assisted") if n % 2 else ("assisted", "manual")
    flip = (n - 1) // 2 % 2
    pairs = sorted({v["pair"] for v in VISITS if v["pair"] != "practice"})
    practice = next(v for v in VISITS if v["pair"] == "practice")
    tasks = []
    for mode in (first, second):
        tasks.append(dict(mode=mode, visit_id=practice["id"], practice=True))
        for pair in pairs:
            slot = (0 if mode == "manual" else 1) ^ flip
            visit = next(v for v in VISITS if v["pair"] == pair and v["slot"] == slot)
            tasks.append(dict(mode=mode, visit_id=visit["id"], practice=False))
    for i, t in enumerate(tasks):
        v = BY_ID[t["visit_id"]]
        t.update(task=i + 1, audio=v["audio"], pair=v["pair"], medicines=len(v["key"]))
    return tasks


def _number(x) -> float | None:
    try:
        return float(str(x).strip())
    except (TypeError, ValueError):
        return None


def check(visit_id: str, meds: list[Med]) -> dict:
    """The one correctness rule for both modes. Returns counts, never the key itself."""
    if visit_id not in BY_ID:
        raise HTTPException(404, "unknown study visit")
    key = {k["drug"]: k for k in BY_ID[visit_id]["key"]}
    rows = [m for m in meds if m.drug]
    names = [m.drug for m in rows]
    given = set(names)
    out = dict(
        expected=len(key),
        missed=len(set(key) - given),
        wrong_names=len(given - set(key)),
        duplicates=len(names) - len(given),
        negation_errors=0,
        dose_errors=0,
    )
    for m in rows:
        k = key.get(m.drug)
        if not k:
            continue
        if bool(m.not_taken) != bool(k["negated"]):
            out["negation_errors"] += 1
        if k["dose_value"] is not None and (
            _number(m.dose_value) != float(k["dose_value"]) or (m.dose_unit or "") != k["dose_unit"]
        ):
            out["dose_errors"] += 1
    out["correct"] = not any(out[k] for k in out if k != "expected")
    return out


class Log:
    def __init__(self, data_dir: Path):
        self.path = data_dir / "study" / "observations.jsonl"
        self.lock = threading.Lock()

    def add(self, row: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def rows(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text("utf-8").splitlines() if line]


CSV_COLUMNS = [
    "saved_at", "participant", "role", "task", "mode", "visit_id", "pair", "practice", "outcome",
    "seconds_to_correct", "seconds_total", "checks", "expected", "first_missed",
    "first_wrong_names", "first_negation_errors", "first_dose_errors", "final_missed",
    "wrong_medicines_accepted", "final_negation_errors", "final_dose_errors",
    "rows_at_start", "names_changed", "rows_removed", "rows_added", "status_changed",
    "dose_changed", "facilitator_note",
]  # fmt: skip


def router(data_dir: Path) -> APIRouter:
    r = APIRouter(prefix="/api/study")
    log = Log(data_dir)

    @r.get("/setup")
    def setup():
        return {"roles": ROLES, "max_checks": MAX_CHECKS}

    @r.get("/plan/{participant}")
    def get_plan(participant: str):
        return plan(participant)

    @r.post("/check")
    def post_check(body: CheckIn):
        return check(body.visit_id, body.meds)

    @r.post("/observations")
    def save(body: Observation):
        if body.role not in ROLES or body.mode not in MODES or body.visit_id not in BY_ID:
            raise HTTPException(422, "unknown role, mode or visit")
        expected = next((t for t in plan(body.participant) if t["task"] == body.task), None)
        if not expected or expected["visit_id"] != body.visit_id or expected["mode"] != body.mode:
            raise HTTPException(422, "task does not match this participant's plan")
        final = check(body.visit_id, [Med(**m) for m in body.final_rows])
        if body.outcome not in ("correct", "incomplete") or (
            body.outcome == "correct" and not final["correct"]
        ):
            raise HTTPException(422, "a correct outcome must pass the server's check")
        row = {"saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"), **body.model_dump()}
        row["final_check"] = final
        log.add(row)
        return {"saved": True, "final_check": final}

    @r.get("/observations.jsonl")
    def raw():
        text = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in log.rows())
        return Response(text, media_type="application/x-ndjson")

    @r.get("/observations.csv")
    def export():
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for x in log.rows():
            first, final, e = x.get("first_check") or {}, x["final_check"], x.get("edits") or {}
            w.writerow(
                dict(
                    saved_at=x["saved_at"], participant=x["participant"], role=x["role"],
                    task=x["task"], mode=x["mode"], visit_id=x["visit_id"],
                    pair=BY_ID[x["visit_id"]]["pair"], practice=x["practice"],
                    outcome=x["outcome"], seconds_to_correct=x["seconds_to_correct"],
                    seconds_total=x["seconds_total"], checks=x["checks"],
                    expected=final["expected"], first_missed=first.get("missed"),
                    first_wrong_names=first.get("wrong_names"),
                    first_negation_errors=first.get("negation_errors"),
                    first_dose_errors=first.get("dose_errors"), final_missed=final["missed"],
                    wrong_medicines_accepted=final["wrong_names"],
                    final_negation_errors=final["negation_errors"],
                    final_dose_errors=final["dose_errors"],
                    rows_at_start=len(x.get("starting_rows") or []),
                    names_changed=e.get("names_changed", 0), rows_removed=e.get("rows_removed", 0),
                    rows_added=e.get("rows_added", 0), status_changed=e.get("status_changed", 0),
                    dose_changed=e.get("dose_changed", 0),
                    facilitator_note=x.get("facilitator_note", ""),
                )
            )  # fmt: skip
        return Response(
            buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=study-observations.csv"},
        )

    return r
