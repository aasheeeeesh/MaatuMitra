"""MaatuMitra Voice: a voice-first visit recorder for frontline health workers (prototype).

Run locally:  uvicorn main:app --port 3000      (from voice_prototype/server)
Docker:       docker compose up                  (from the repository root)

No secret keys are needed. Kannada speech is recognized locally; Hindi and Tamil use the
browser's own speech recognition (the page says so). Synthetic demo data only.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import extract as ex
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from speech import KannadaRecognizer
from store import Store

HERE = Path(__file__).parent
DATA_DIR = Path(os.environ.get("MAATUMITRA_DATA_DIR", HERE / "data"))
MODEL_DIR = Path(os.environ.get("MAATUMITRA_MODEL_DIR", DATA_DIR / "model"))
MAX_AUDIO_BYTES = 16_000 * 2 * 300 + 1024  # 5 minutes of 16 kHz 16-bit mono

app = FastAPI(title="MaatuMitra Voice")
store = Store(DATA_DIR)
recognizer = KannadaRecognizer(MODEL_DIR, threads=int(os.environ.get("MAATUMITRA_THREADS", "2")))
if os.environ.get("MAATUMITRA_SPEECH", "on") != "off":
    recognizer.start_background()
else:
    recognizer.status, recognizer.detail = (
        "error",
        "local speech turned off (MAATUMITRA_SPEECH=off)",
    )


def seed_demo_visits() -> None:
    """First start only: a few demo drafts so the doctor screen is not empty.
    Each comes from a bundled sample recording and the recognizer's real output on it."""
    if (
        any(v.get("demo") for v in store.visits())
        or os.environ.get("MAATUMITRA_DEMO_VISITS", "on") == "off"
    ):
        return
    import json
    import shutil

    demos = json.loads((HERE / "demo_visits.json").read_text(encoding="utf-8"))
    for i, d in enumerate(reversed(demos)):  # oldest first, so the list shows the first one on top
        for f in d["fields"]:
            f["sentence"] = ex.item_sentence(f, d["lang"])
            f["sentence_en"] = ex.item_sentence(f, "en")
        body = {
            k: d[k]
            for k in (
                "patient_id",
                "lang",
                "transcript",
                "fields",
                "suggestions",
                "noisy",
                "engine",
            )
        }
        body["demo"] = True
        v = store.create_visit(body)
        v["created"] = time.time() - 3600 * (len(demos) - i)
        shutil.copyfile(HERE / "static" / "samples" / d["audio"], store.audio_path(v["id"]))
        v["has_audio"] = True
        if d["status"] == "approved":
            v.update(
                status="approved", approved_by="Dr. Rao (demo)", approved_at=v["created"] + 600
            )
        store.save(v)


seed_demo_visits()


class TextIn(BaseModel):
    text: str
    lang: str = "kn"
    words: list[dict] | None = None


class VisitIn(BaseModel):
    patient_id: str
    lang: str
    transcript: str
    fields: list[dict]
    suggestions: list[dict] = []
    noisy: bool = False
    engine: str = ""


class ApproveIn(BaseModel):
    doctor: str
    fields: list[dict]


def _lang(lang: str) -> str:
    if lang not in ex.LANGS:
        raise HTTPException(400, f"language must be one of {', '.join(ex.LANGS)}")
    return lang


def _role(role: str | None, *allowed: str) -> None:
    if role not in allowed:
        raise HTTPException(403, f"this action needs the {' or '.join(allowed)} role")


@app.get("/api/status")
def status():
    langs = [
        {k: ex.pack(code)[k] for k in ("lang", "name", "bcp47", "speech")} for code in ex.LANGS
    ]
    return {
        "speech": {"status": recognizer.status, "detail": recognizer.detail},
        "languages": langs,
    }


@app.get("/api/packs/{lang}")
def pack_text(lang: str):
    p = ex.pack(_lang(lang))
    return {
        "prompts": p["prompts"],
        "words": p["words"],
        "bcp47": p["bcp47"],
        "speech": p["speech"],
    }


@app.get("/api/patients")
def patients():
    return store.patients()


@app.post("/api/transcribe")
async def transcribe(request: Request, lang: str = "kn"):
    """Kannada audio (16-bit PCM WAV) -> words with confidence, plus noise and silence checks."""
    if _lang(lang) != "kn":
        raise HTTPException(400, "Only Kannada is recognized locally; use browser speech")
    body = await request.body()
    if not body or len(body) > MAX_AUDIO_BYTES:
        raise HTTPException(413 if body else 400, "Send up to 5 minutes of WAV audio")
    if recognizer.status != "ready":
        return JSONResponse(
            {"error": "speech_not_ready", "status": recognizer.status, "detail": recognizer.detail},
            503,
        )
    started = time.perf_counter()
    try:
        result = recognizer.transcribe(body).as_dict()
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    result["seconds"] = round(time.perf_counter() - started, 2)
    return result


@app.post("/api/patient-match")
def patient_match(body: TextIn):
    return {"patient": ex.match_patient(body.text, store.patients(), _lang(body.lang))}


@app.post("/api/extract")
def extract(body: TextIn):
    lang = _lang(body.lang)
    out = ex.extract(body.text, lang, body.words)
    for f in out["fields"]:
        f["sentence"] = ex.item_sentence(f, lang)
        f["sentence_en"] = ex.item_sentence(f, "en")
    return out


@app.post("/api/yesno")
def yesno(body: TextIn):
    return {"answer": ex.yes_no(body.text, _lang(body.lang))}


@app.post("/api/visits")
def create_visit(body: VisitIn, x_demo_role: str | None = Header(None)):
    _role(x_demo_role, "worker")
    if not store.patient(body.patient_id):
        raise HTTPException(404, "unknown patient")
    _lang(body.lang)
    return store.create_visit(body.model_dump())


@app.post("/api/visits/{vid}/audio")
async def visit_audio(vid: str, request: Request, x_demo_role: str | None = Header(None)):
    _role(x_demo_role, "worker")
    visit = store.visit(vid)
    if not visit:
        raise HTTPException(404, "no such visit")
    data = await request.body()
    if not data.startswith(b"RIFF") or len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(400, "send WAV audio")
    store.audio_path(vid).write_bytes(data)
    visit["has_audio"] = True
    store.save(visit)
    return {"ok": True}


@app.get("/api/visits")
def visits(x_demo_role: str | None = Header(None)):
    _role(x_demo_role, "worker", "doctor")
    return store.visits()


@app.get("/api/visits/{vid}")
def visit(vid: str, x_demo_role: str | None = Header(None)):
    _role(x_demo_role, "worker", "doctor")
    v = store.visit(vid)
    if not v:
        raise HTTPException(404, "no such visit")
    return v


@app.get("/api/visits/{vid}/audio")
def visit_audio_get(vid: str, role: str = ""):
    _role(role, "doctor", "worker")  # query parameter, so an <audio> element can load it
    path = store.audio_path(vid)
    if not path.is_file():
        raise HTTPException(404, "no audio for this visit")
    return FileResponse(path, media_type="audio/wav")


@app.post("/api/visits/{vid}/approve")
def approve(vid: str, body: ApproveIn, x_demo_role: str | None = Header(None)):
    """Doctor approval. Every field must be checked; each change is logged."""
    _role(x_demo_role, "doctor")
    v = store.visit(vid)
    if not v:
        raise HTTPException(404, "no such visit")
    if v["status"] != "draft":
        raise HTTPException(409, "already approved")
    unchecked = [f["id"] for f in body.fields if f.get("check") != "confirmed"]
    if unchecked:
        raise HTTPException(422, f"check every item first: {', '.join(unchecked)}")
    old = {f["id"]: f for f in v["fields"]}
    now = time.time()
    for f in body.fields:
        before = old.get(f["id"], {})
        for key in ("name", "status", "dose", "days"):
            if before.get(key) != f.get(key):
                v["audit"].append(
                    {
                        "by": body.doctor,
                        "at": now,
                        "field": f["id"],
                        "what": key,
                        "old": before.get(key),
                        "new": f.get(key),
                    }
                )
    v.update(fields=body.fields, status="approved", approved_by=body.doctor, approved_at=now)
    store.save(v)
    return v


NO_CACHE = {"Cache-Control": "no-cache"}  # always load the current page after an update


@app.get("/")
def home():
    return FileResponse(HERE / "static" / "home.html", headers=NO_CACHE)


@app.get("/app")
def voice_app():
    return FileResponse(HERE / "static" / "index.html", headers=NO_CACHE)


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
