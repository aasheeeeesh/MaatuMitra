"""MaatuMitra Voice: a voice-first visit recorder for frontline health workers (prototype).

Run locally:  uvicorn main:app --port 3000      (from voice_prototype/server)
Docker:       docker compose up                  (from the repository root)

Kannada speech is recognized locally. No secret keys are needed. Synthetic demo data only.
"""

from __future__ import annotations

import os
import time
import wave
from functools import lru_cache
from pathlib import Path

import extract as ex
import study
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from medicine_agreement import (
    attach_conflicts,
    compound_conflicts,
    confirmed_by_both,
    normalized_reading,
    prefill_names,
)
from medicine_context import combine
from medicine_relisten import check_audio, load_model
from pydantic import BaseModel
from speech import KannadaRecognizer, read_wav
from store import Store

HERE = Path(__file__).parent
DATA_DIR = Path(os.environ.get("MAATUMITRA_DATA_DIR", HERE / "data"))
MODEL_DIR = Path(os.environ.get("MAATUMITRA_MODEL_DIR", DATA_DIR / "model"))
SECOND_MODEL_DIR = os.environ.get("MAATUMITRA_SECOND_MODEL_DIR")
PREFILL_ORIGINS = {"matched_audio_and_spelling", "confirmed_on_audio_excerpt"}
WORKER_ORIGINS = {"worker_kept", "worker_added"}  # the doctor may also remove these
# Shared by both recognizers. 4 threads cut median latency 3.44 s -> 2.48 s on 160 DEV WAVs
# (16-core Windows PC, identical transcripts); see EVIDENCE-2026-12-10.md.
THREADS = int(os.environ.get("MAATUMITRA_THREADS", str(min(4, os.cpu_count() or 2))))


@lru_cache(maxsize=1)
def second_model(directory):
    try:
        return load_model(directory, threads=THREADS), None
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


MAX_AUDIO_BYTES = 16_000 * 2 * 300 + 1024  # 5 minutes of 16 kHz 16-bit mono

app = FastAPI(title="MaatuMitra Voice")
store = Store(DATA_DIR)
recognizer = KannadaRecognizer(
    MODEL_DIR,
    threads=THREADS,
    medicine_mode=os.environ.get("MAATUMITRA_MEDICINE_MODE", "combined"),
)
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
    medicine_candidates: list[dict] = []


class VisitIn(BaseModel):
    patient_id: str
    lang: str
    transcript: str
    fields: list[dict]
    suggestions: list[dict] = []
    noisy: bool = False
    engine: str = ""
    worker_changes: list[dict] = []


class ApproveIn(BaseModel):
    dismissed_suggestions: list[int] = []
    rejected_prefills: list[str] = []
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
    langs = [{k: ex.pack("kn")[k] for k in ("lang", "name", "bcp47", "speech")}]
    return {
        "speech": {
            "status": recognizer.status,
            "detail": recognizer.detail,
            "medicine_mode": recognizer.medicine_mode,
            "acoustic_context_available": bool(recognizer.decoder),
            "prefill_version": 1,
            "second_model_configured": bool(SECOND_MODEL_DIR),
        },
        "languages": langs,
    }


@app.get("/api/packs/{lang}")
def pack_text(lang: str):
    p = ex.pack(_lang(lang))
    return {
        "drugs": [
            {
                "id": d["id"],
                "antibiotic": d["antibiotic"],
                "local": ex.local_name({"name": d["id"], "type": "medicine"}, lang),
            }
            for d in p["drugs"]
        ],
        "prompts": p["prompts"],
        "words": p["words"],
        "bcp47": p["bcp47"],
        "speech": p["speech"],
    }


@app.get("/api/patients")
def patients():
    return store.patients()


@app.post("/api/transcribe")
async def transcribe(request: Request, lang: str = "kn", medicine_context: bool = False):
    """Kannada audio (16-bit PCM WAV) -> words with confidence, plus noise and silence checks."""
    if _lang(lang) != "kn":
        raise HTTPException(400, "This demo recognizes Kannada speech")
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
        result = recognizer.transcribe(body, medicine_context=medicine_context).as_dict()
    except (ValueError, wave.Error, EOFError) as exc:
        raise HTTPException(400, str(exc) or "Invalid WAV audio") from exc
    if medicine_context and result["speech"]:
        draft = extract(
            TextIn(
                text=result["text"],
                lang="kn",
                words=result["words"],
                medicine_candidates=result["medicine_candidates"],
            )
        )
        if SECOND_MODEL_DIR and draft["suggestions"]:
            model, error = second_model(SECOND_MODEL_DIR)
            if model is None:
                draft["second_check_unavailable"] = error
            else:
                check_audio(draft, result, read_wav(body), model)
        result["visit_draft"] = draft
    result["seconds"] = round(time.perf_counter() - started, 2)
    return result


@app.post("/api/patient-match")
def patient_match(body: TextIn):
    return {"patient": ex.match_patient(body.text, store.patients(), _lang(body.lang))}


@app.post("/api/extract")
def extract(body: TextIn):
    lang = _lang(body.lang)
    out = ex.extract(body.text, lang, body.words)
    if lang == "kn" and body.medicine_candidates:
        legal = {d["id"] for d in ex.pack("kn")["drugs"]}
        valid = [
            c
            for c in body.medicine_candidates
            if isinstance(c.get("drug"), str)
            and c["drug"] in legal
            and isinstance(c.get("heard"), str)
            and c["heard"].strip()
            and c.get("source") in ("acoustic_vocabulary", "spoken_form")
            and all(type(c.get(k)) in (int, float) for k in ("audio_start", "audio_end"))
            and 0 <= c["audio_start"] < c["audio_end"] <= 300
        ]
        conflicts = compound_conflicts(out, valid, body.words, ex.pack("kn"))
        if body.words and body.text.split() == [w.get("text") for w in body.words]:
            prefill_names(out, body.words, valid, ex.pack("kn"), ex.norm, ex._is_negation)
        agreed = confirmed_by_both(valid)
        out["suggestions"] = attach_conflicts(combine(out, [*agreed, *valid]), conflicts)
        out["medicine_reading"] = (
            normalized_reading(body.words or [], valid, ex.pack("kn"), ex.norm, ex._is_negation)
            if body.words
            else body.text
        )
    elif lang == "kn" and body.words:  # no acoustic candidates: still check shortened names
        conflicts = compound_conflicts(out, [], body.words, ex.pack("kn"))
        out["suggestions"] = attach_conflicts(out["suggestions"], conflicts)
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
    if not store.attach_draft_audio(vid, data):
        raise HTTPException(409, "Audio is locked after approval")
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
    ids = {f["id"] for f in body.fields}
    rejected = set(body.rejected_prefills)
    removable = {k for k, f in old.items() if f.get("origin") in PREFILL_ORIGINS | WORKER_ORIGINS}
    if (
        rejected - removable
        or rejected & ids
        or len(ids) != len(body.fields)
        or old.keys() - rejected - ids
    ):
        raise HTTPException(422, "Keep each original field or explicitly reject a prefilled name")
    resolved = set(body.dismissed_suggestions)
    choices = v.get("suggestions", [])
    valid = set(range(len(choices)))
    if not resolved <= valid:
        raise HTTPException(422, "Unknown medicine suggestion")
    now = time.time()
    for key in sorted(rejected):
        v["audit"].append(
            dict(
                by=body.doctor,
                at=now,
                what="rejected_prefill",
                field=key,
                drug=old[key]["name"],
                evidence=old[key]["evidence"],
                audio_start=old[key]["audio_start"],
                audio_end=old[key]["audio_end"],
            )
        )
    for f in body.fields:
        if f["id"] in removable:
            before = old[f["id"]]
            if (
                f.get("name") != before["name"]
                or f.get("type") != "medicine"
                or f.get("status") not in {"mentioned", "taken", "not_taken"}
            ):
                raise HTTPException(422, "Check or reject the prefilled medicine name")
            for k in ("origin", "critical", "evidence", "audio_start", "audio_end"):
                f[k] = before[k]
            for k in (
                "second_transcript",
                "second_audio_start",
                "second_audio_end",
                "flagged_by_worker",
                "model_proposal",
                "alternatives",
                "context",
            ):
                if k in before:
                    f[k] = before[k]
                else:
                    f.pop(k, None)
            v["audit"].append(
                dict(
                    by=body.doctor, at=now, what="confirmed_prefill", field=f["id"], drug=f["name"]
                )
            )

        if f["id"] in old:
            continue
        index = f.get("review_suggestion")
        if type(index) is not int or index not in valid or index in resolved:
            raise HTTPException(422, "New medicines must come from a distinct reviewed suggestion")
        candidate = choices[index]
        if (
            f.get("name") not in candidate.get("alternatives", [candidate["drug"]])
            or f.get("type") != "medicine"
            or f.get("status") not in {"mentioned", "taken", "not_taken"}
        ):
            raise HTTPException(422, "Invalid confirmed medicine")
        resolved.add(index)
        f.update(
            evidence=candidate["heard"],
            audio_start=candidate.get("audio_start"),
            audio_end=candidate.get("audio_end"),
            critical=True,
        )
    if resolved != valid:
        raise HTTPException(422, "Resolve each suggested medicine before approval")
    for i in body.dismissed_suggestions:
        v["audit"].append(
            {
                "by": body.doctor,
                "at": now,
                "what": "dismissed_suggestion",
                "drug": choices[i]["drug"],
            }
        )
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
    if not store.approve_draft(v):
        raise HTTPException(409, "already approved")
    return store.visit(vid)


NO_CACHE = {"Cache-Control": "no-cache"}  # always load the current page after an update


@app.get("/")
def home():
    return FileResponse(HERE / "static" / "home.html", headers=NO_CACHE)


@app.get("/app")
def voice_app():
    return FileResponse(HERE / "static" / "index.html", headers=NO_CACHE)


@app.get("/study")
def study_page():
    return FileResponse(HERE / "static" / "study.html", headers=NO_CACHE)


app.include_router(study.router(DATA_DIR))


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
