"""Patients API: list/search, CRUD, detail overview, bulk import."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from app import db
from app.config import ADMIN_USER_ID
from app.security import current_user, scope_of
from app.services import data_io, importer, ml_engine, repo

router = APIRouter(prefix="/api/patients", tags=["patients"])
log = logging.getLogger("healthguard.import")

MAX_UPLOAD = 15 * 1024 * 1024


class PatientIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    age: int = Field(ge=0, le=125)
    gender: str = Field(default="", max_length=20)
    contact: str = Field(default="", max_length=40)
    address: str = Field(default="", max_length=250)
    conditions: str = Field(default="", max_length=500)
    medications: str = Field(default="", max_length=500)
    emergency_contact: str = Field(default="", max_length=120)
    caregiver_id: str | None = None  # admin only

    @field_validator("full_name", "contact", "address", "conditions", "medications", "emergency_contact")
    @classmethod
    def _strip(cls, v):
        return (v or "").strip()


def _owner_for(user: dict, requested: str | None) -> str:
    if not user.get("is_admin"):
        return user["user_id"]
    if requested and requested != ADMIN_USER_ID:
        if not db.get("users", requested):
            raise HTTPException(status_code=400, detail="Selected caregiver does not exist.")
        return requested
    return requested or ADMIN_USER_ID


@router.get("")
def list_patients(
    q: str = "",
    risk: str = Query("", description="Low|Moderate|High|None"),
    sort: str = Query("name", pattern="^(name|age|score|recent|risk)$"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=200),
    user: dict = Depends(current_user),
):
    scope = scope_of(user)
    patients, mode = repo.search_patients(scope, q)
    rows = repo.patient_rollup(patients, repo.list_logs(scope))

    if risk:
        want = None if risk == "None" else f"{risk} Risk"
        rows = [r for r in rows if r["last_risk_label"] == want]

    keyed = mode not in ("semantic", "hybrid")  # keep relevance order for semantic results
    if keyed or sort != "name":
        if sort == "name":
            rows.sort(key=lambda r: r["full_name"].lower())
        elif sort == "age":
            rows.sort(key=lambda r: -(r["age"] or 0))
        elif sort == "score":
            rows.sort(key=lambda r: r["health_score"] if r["health_score"] is not None else 999)
        elif sort == "recent":
            rows.sort(key=lambda r: r["last_log_at"] or "", reverse=True)
        elif sort == "risk":
            rows.sort(key=lambda r: -(r["last_risk_score"] or -1))

    total = len(rows)
    start = (page - 1) * size
    owners = {}
    if user.get("is_admin"):
        owners = {u["user_id"]: u["full_name"] for u in db.find("users")}
    items = rows[start:start + size]
    for r in items:
        r["caregiver_name"] = owners.get(r["caregiver_id"], r["caregiver_id"]) if owners else None
    return {"items": items, "total": total, "page": page, "size": size, "search_mode": mode,
            "semantic_available": db.semantic_available()}


@router.get("/options")
def patient_options(user: dict = Depends(current_user)):
    """Lightweight list for patient pickers."""
    return [{"id": p["patient_id"], "name": p["full_name"], "age": p["age"], "gender": p["gender"],
             "contact": p["contact"], "conditions": p["conditions"]}
            for p in repo.list_patients(scope_of(user))]


@router.get("/caregivers")
def caregivers(user: dict = Depends(current_user)):
    if not user.get("is_admin"):
        return []
    return [{"id": u["user_id"], "name": f"{u['full_name']} (@{u['username']})"} for u in db.find("users")]


@router.get("/import/template")
def import_template(_: dict = Depends(current_user)):
    return Response(data_io.template_bytes(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="healthguard_patient_template.xlsx"'})


async def _read_upload(file: UploadFile) -> bytes:
    content = await file.read()
    if len(content) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail="File is too large (max 15 MB).")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    return content


@router.post("/import/preview")
async def import_preview(file: UploadFile = File(...), sheet: str = Form(""), use_ai: bool = Form(True),
                         _: dict = Depends(current_user)):
    content = await _read_upload(file)
    try:
        return importer.preview(file.filename or "", content, sheet or None, use_ai)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        log.exception("Import preview failed")
        raise HTTPException(status_code=400, detail="Could not read that file. Is it a valid Excel or CSV file?")


@router.post("/import")
async def import_commit(file: UploadFile = File(...), caregiver_id: str = Form(""), sheet: str = Form(""),
                        mapping: str = Form(""), user: dict = Depends(current_user)):
    content = await _read_upload(file)
    owner = _owner_for(user, caregiver_id or None)
    try:
        m = json.loads(mapping) if mapping else None
        if m is not None and not isinstance(m, dict):
            raise ValueError("Invalid column mapping.")
        return importer.commit(file.filename or "", content, owner, m, sheet or None)
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("", status_code=201)
def create_patient(body: PatientIn, user: dict = Depends(current_user)):
    data = body.model_dump(exclude={"caregiver_id"})
    data["caregiver_id"] = _owner_for(user, body.caregiver_id)
    data["registered_at"] = repo.now()
    return db.insert("patients", data)


@router.get("/{patient_id}")
def get_patient(patient_id: str, user: dict = Depends(current_user)):
    return repo.get_patient(scope_of(user), patient_id)


@router.put("/{patient_id}")
def update_patient(patient_id: str, body: PatientIn, user: dict = Depends(current_user)):
    existing = repo.get_patient(scope_of(user), patient_id)
    data = body.model_dump(exclude={"caregiver_id"})
    if user.get("is_admin") and body.caregiver_id:
        data["caregiver_id"] = _owner_for(user, body.caregiver_id)
    existing.update(data)
    return db.upsert("patients", existing)


@router.delete("/{patient_id}")
def delete_patient(patient_id: str, user: dict = Depends(current_user)):
    repo.get_patient(scope_of(user), patient_id)
    repo.delete_patient(patient_id)
    return {"ok": True}


@router.get("/{patient_id}/overview")
def patient_overview(patient_id: str, user: dict = Depends(current_user)):
    scope = scope_of(user)
    patient = repo.get_patient(scope, patient_id)
    logs = repo.list_logs(None, patient_id)
    roll = repo.patient_rollup([patient], logs)[0]
    anomalies = ml_engine.detect_anomalies(logs)
    return {
        "patient": roll,
        "logs": [{**l, "anomaly": l["log_id"] in anomalies} for l in logs[:200]],
        "trends": ml_engine.trend_report(logs),
        "summary": ml_engine.vitals_summary(logs),
        "care_plan": repo.latest_care_plan(patient_id),
        "care_plan_count": len(repo.list_care_plans(None, patient_id)),
        "interventions": repo.list_interventions(None, patient_id)[:20],
        "normal_ranges": {k: {"label": v[0], "unit": v[1], "low": v[2], "high": v[3]}
                          for k, v in ml_engine.VITALS.items()},
    }
