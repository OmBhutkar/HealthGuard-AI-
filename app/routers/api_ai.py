"""AI API: care plans, AI tools, RAG assistant, knowledge base, voice transcription."""

from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import db
from app.config import settings
from app.routers.api_data import VitalsIn
from app.security import current_user, scope_of
from app.services import ai, ml_engine, rag, repo

router = APIRouter(prefix="/api", tags=["ai"])


def _latest(patient_id: str) -> dict | None:
    logs = repo.list_logs(None, patient_id, limit=1)
    return logs[0] if logs else None


def patient_context(patient: dict) -> str:
    """Structured patient record injected into assistant prompts."""
    logs = repo.list_logs(None, patient["patient_id"])
    lines = [
        f"Name: {patient['full_name']} (ID {patient['patient_id']}), {patient['age']} years, {patient['gender']}",
        f"Conditions: {patient['conditions'] or 'none recorded'}",
        f"Medications: {patient['medications'] or 'none recorded'}",
    ]
    if logs:
        l = logs[0]
        lines.append(
            f"Latest vitals ({l['timestamp']}): HR {l['heart_rate']} bpm, BP {l['blood_pressure_sys']}/"
            f"{l['blood_pressure_dia']} mmHg, Temp {l['temperature']} °C, SpO2 {l['oxygen_saturation']}%, "
            f"Glucose {l['glucose_level']} mg/dL, Pain {l['pain_level']}/10, Weight {l['weight']} kg — "
            f"{l['risk_label']} ({l['risk_score']}/100)")
        trends = ml_engine.trend_report(logs)
        moving = [f"{m.replace('_', ' ')} {t['direction']} ({t['pct_change']:+.1f}%)"
                  for m, t in trends.items() if t["direction"] in ("increasing", "decreasing")]
        if moving:
            lines.append("Trends: " + "; ".join(moving))
        hs = ml_engine.health_score(logs)
        lines.append(f"Readings on file: {len(logs)}; health score {hs}/100")
    else:
        lines.append("No vital-sign readings recorded yet.")
    plan = repo.latest_care_plan(patient["patient_id"])
    if plan:
        lines.append(f"Current care plan ({plan['created_at']}): goals — {plan['goals']}; "
                     f"monitoring — {plan['monitoring']}")
    ivs = repo.list_interventions(None, patient["patient_id"])[:3]
    for i in ivs:
        lines.append(f"Intervention {i['timestamp']} [{i['status']}]: {i['trigger'][:160]}")
    return "\n".join(lines)


# ── Care plans ───────────────────────────────────────────────────────────────────────

class CarePlanIn(VitalsIn):
    patient_id: str
    focus: str = Field(default="", max_length=500)
    use_knowledge: bool = True


@router.post("/care-plans/generate")
def generate_plan(body: CarePlanIn, user: dict = Depends(current_user)):
    patient = repo.get_patient(scope_of(user), body.patient_id)
    vitals = body.model_dump(include=set(VitalsIn.model_fields))
    score, label = ml_engine.compute_risk_score(vitals)
    guidance = []
    if body.use_knowledge:
        q = f"home care plan for {patient['conditions'] or 'older adult'} {body.focus} " + \
            " ".join(t["label"] + " " + t["direction"] for t in ml_engine.generate_risk_triggers(vitals))
        guidance = rag.retrieve(q, scope_of(user), k=4)
    plan = ai.generate_care_plan(patient, vitals, label, score, guidance, body.focus)
    saved = repo.save_care_plan(patient, plan, label, score)
    return {"plan": saved, "sources": guidance}


@router.get("/care-plans/{patient_id}")
def care_plan_history(patient_id: str, user: dict = Depends(current_user)):
    repo.get_patient(scope_of(user), patient_id)
    return repo.list_care_plans(None, patient_id)


@router.delete("/care-plans/item/{plan_id}")
def delete_care_plan(plan_id: str, user: dict = Depends(current_user)):
    plan = db.get("care_plans", plan_id)
    scope = scope_of(user)
    if not plan or (scope and plan["caregiver_id"] != scope):
        raise HTTPException(status_code=404, detail="Care plan not found.")
    db.delete("care_plans", ids=[plan_id])
    return {"ok": True}


# ── Patient AI tools ─────────────────────────────────────────────────────────────────

@router.post("/ai/summary/{patient_id}")
def health_summary(patient_id: str, user: dict = Depends(current_user)):
    patient = repo.get_patient(scope_of(user), patient_id)
    logs = repo.list_logs(None, patient_id)
    if not logs:
        raise HTTPException(status_code=400, detail="Log at least one vital-sign reading first.")
    trends = {m: {k: t[k] for k in ("direction", "pct_change")} for m, t in ml_engine.trend_report(logs).items()}
    latest = {k: logs[0][k] for k in repo.VITAL_FIELDS + ["risk_score", "risk_label", "timestamp"]}
    return {"text": ai.generate_health_summary(patient, ml_engine.vitals_summary(logs), trends, latest)}


@router.post("/ai/medication-schedule/{patient_id}")
def medication_schedule(patient_id: str, user: dict = Depends(current_user)):
    patient = repo.get_patient(scope_of(user), patient_id)
    return {"text": ai.generate_medication_schedule(patient)}


class MedReviewIn(BaseModel):
    patient_id: str
    extra_medications: str = Field(default="", max_length=500)


@router.post("/ai/medication-review")
def medication_review(body: MedReviewIn, user: dict = Depends(current_user)):
    patient = repo.get_patient(scope_of(user), body.patient_id)
    if not (patient["medications"] or body.extra_medications.strip()):
        raise HTTPException(status_code=400, detail="This patient has no medications listed. Add some to review.")
    return ai.medication_review(patient, body.extra_medications.strip())


class TriageIn(BaseModel):
    symptoms: str = Field(min_length=3, max_length=2000)
    patient_id: str | None = None


@router.post("/ai/triage")
def triage(body: TriageIn, user: dict = Depends(current_user)):
    patient = repo.get_patient(scope_of(user), body.patient_id) if body.patient_id else None
    latest = _latest(patient["patient_id"]) if patient else None
    if latest:
        latest = {k: latest[k] for k in repo.VITAL_FIELDS + ["timestamp", "risk_label"]}
    guidance = rag.retrieve(body.symptoms, scope_of(user), k=3)
    result = ai.symptom_triage(body.symptoms, patient, latest, guidance)
    result["sources"] = [{"title": g["title"], "score": g["score"]} for g in guidance]
    return result


class ExtractIn(BaseModel):
    text: str = Field(min_length=3, max_length=2000)


@router.post("/ai/extract-vitals")
def extract_vitals(body: ExtractIn, _: dict = Depends(current_user)):
    return ai.extract_vitals(body.text)


@router.post("/ai/transcribe")
async def transcribe(file: UploadFile = File(...), _: dict = Depends(current_user)):
    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=400, detail="No audio was recorded.")
    if len(audio) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Recording is too long.")
    return {"text": ai.transcribe(file.filename or "voice.webm", audio)}


_briefings: dict[str, tuple[float, str]] = {}


@router.get("/ai/briefing")
def briefing(refresh: bool = False, user: dict = Depends(current_user)):
    from app.routers.api_data import dashboard
    key = user["user_id"]
    cached = _briefings.get(key)
    if cached and not refresh and time.time() - cached[0] < 1800:
        return {"text": cached[1], "cached": True}
    data = dashboard(user)
    text = ai.daily_briefing(user["full_name"], data["stats"], data["attention"],
                             [i for i in data["recent_interventions"] if i["status"] != "Resolved"])
    _briefings[key] = (time.time(), text)
    return {"text": text, "cached": False}


# ── Assistant (RAG chat) ─────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str
    content: str


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[ChatMessage] = []
    patient_id: str | None = None
    use_knowledge: bool = True


@router.post("/assistant/chat")
def chat(body: ChatIn, user: dict = Depends(current_user)):
    """Streams NDJSON events: {"type":"meta"} → {"type":"delta","text"}… → {"type":"done"}."""
    scope = scope_of(user)
    context, patient_name = "", None
    if body.patient_id:
        patient = repo.get_patient(scope, body.patient_id)
        context, patient_name = patient_context(patient), patient["full_name"]
    knowledge = []
    if body.use_knowledge:
        q = body.message
        if patient_name and len(body.message) < 120:
            q += " " + (repo.get_patient(scope, body.patient_id)["conditions"] or "")
        knowledge = rag.retrieve(q, scope, k=4)

    history = [m.model_dump() for m in body.history]
    deltas = ai.stream_chat(history, body.message, context, knowledge)  # raises AIUnavailable early

    def events():
        yield json.dumps({"type": "meta", "patient": patient_name,
                          "sources": [{"n": i + 1, "title": k["title"], "score": k["score"],
                                       "excerpt": k["text"][:280]} for i, k in enumerate(knowledge)]}) + "\n"
        for d in deltas:
            yield json.dumps({"type": "delta", "text": d}) + "\n"
        yield json.dumps({"type": "done"}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class FollowIn(BaseModel):
    question: str
    answer: str


@router.post("/assistant/followups")
def followups(body: FollowIn, _: dict = Depends(current_user)):
    return {"questions": ai.suggest_followups(body.question, body.answer)}


# ── Knowledge base ───────────────────────────────────────────────────────────────────

@router.get("/knowledge")
def knowledge_list(user: dict = Depends(current_user)):
    return {"available": rag.available(), "documents": rag.list_documents(scope_of(user)),
            "loading": settings.semantic_search and not rag.available() and not rag._failed}


@router.post("/knowledge", status_code=201)
async def knowledge_upload(file: UploadFile = File(...), title: str = Form(""),
                           user: dict = Depends(current_user)):
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Document is too large (max 10 MB).")
    try:
        text = rag.extract_text(file.filename or "", content)
        return rag.add_document(title.strip() or (file.filename or "Document").rsplit(".", 1)[0],
                                text, f"upload:{file.filename}", user["user_id"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.delete("/knowledge/{doc_id}")
def knowledge_delete(doc_id: str, user: dict = Depends(current_user)):
    try:
        rag.delete_document(doc_id, scope_of(user))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except KeyError:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"ok": True}


class SearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=500)


@router.post("/knowledge/search")
def knowledge_search(body: SearchIn, user: dict = Depends(current_user)):
    return rag.retrieve(body.query, scope_of(user), k=6, min_score=0.2)
