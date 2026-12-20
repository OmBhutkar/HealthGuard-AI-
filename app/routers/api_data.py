"""Vitals, dashboard, analytics, interventions, exports, reports and admin API."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app import db
from app.security import admin_required, current_user, scope_of
from app.services import ai, data_io, ml_engine, repo, reports

router = APIRouter(prefix="/api", tags=["data"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class VitalsIn(BaseModel):
    heart_rate: float = Field(ge=20, le=260)
    blood_pressure_sys: float = Field(ge=50, le=260)
    blood_pressure_dia: float = Field(ge=30, le=180)
    temperature: float = Field(ge=30, le=44)
    oxygen_saturation: float = Field(ge=50, le=100)
    glucose_level: float = Field(ge=20, le=700)
    weight: float | None = Field(default=None, ge=1, le=350)
    pain_level: float = Field(default=0, ge=0, le=10)


class LogIn(VitalsIn):
    patient_id: str
    notes: str = Field(default="", max_length=1000)
    trigger_intervention: bool = False


class StatusIn(BaseModel):
    status: str


def _names(scope) -> dict[str, str]:
    return {p["patient_id"]: p["full_name"] for p in repo.list_patients(scope)}


def _fallback_recommendation(triggers: list[dict], label: str) -> str:
    lines = []
    if label == "High Risk":
        lines.append("- Contact the patient's doctor now; call emergency services if the patient is "
                     "breathless, confused, has chest pain or is unresponsive.")
    advice = {
        "oxygen_saturation": "Sit the patient upright, check the oximeter placement and recheck SpO₂ in 5 minutes.",
        "heart_rate": "Have the patient rest quietly and recheck pulse in 10 minutes.",
        "blood_pressure_sys": "Recheck blood pressure after 5 minutes of seated rest; confirm medications were taken.",
        "blood_pressure_dia": "Recheck blood pressure after rest and note any headache or dizziness.",
        "temperature": "Encourage fluids, use light clothing and recheck temperature within the hour.",
        "glucose_level": "Recheck glucose; follow the patient's hypo/hyperglycaemia plan.",
        "pain_level": "Assess pain location and give prescribed pain relief if due.",
    }
    for t in triggers:
        if t["metric"] in advice:
            lines.append(f"- {t['label']}: {advice[t['metric']]}")
    lines.append("- Log a follow-up reading and document any symptoms.")
    return "\n".join(lines)


# ── Vitals / monitoring ──────────────────────────────────────────────────────────────

@router.post("/vitals/preview")
def vitals_preview(body: VitalsIn, _: dict = Depends(current_user)):
    v = body.model_dump()
    score, label = ml_engine.compute_risk_score(v)
    return {"risk_score": score, "risk_label": label,
            "triggers": ml_engine.generate_risk_triggers(v),
            "severities": ml_engine.vital_severities(v)}


@router.post("/vitals", status_code=201)
def save_vitals(body: LogIn, user: dict = Depends(current_user)):
    patient = repo.get_patient(scope_of(user), body.patient_id)
    vitals = body.model_dump(exclude={"patient_id", "notes", "trigger_intervention"})
    log = repo.add_health_log(patient, user["user_id"], vitals, body.notes)
    result = {"log": log, "intervention": None, "ai_error": None}

    if body.trigger_intervention:
        triggers = ml_engine.generate_risk_triggers(vitals)
        try:
            rec = ai.recommend_intervention(patient, vitals, triggers, log["risk_label"])
            status = "Active"
        except ai.AIUnavailable as exc:
            rec = _fallback_recommendation(triggers, log["risk_label"])
            status = "Pending"
            result["ai_error"] = f"{exc} A rule-based recommendation was used instead."
        result["intervention"] = repo.add_intervention(
            patient, ml_engine.triggers_text(triggers), rec, status)
    return result


@router.get("/vitals")
def list_vitals(patient_id: str | None = None, limit: int = Query(100, ge=1, le=2000),
                user: dict = Depends(current_user)):
    scope = scope_of(user)
    if patient_id:
        repo.get_patient(scope, patient_id)
    return repo.list_logs(scope, patient_id, limit)


@router.delete("/vitals/{log_id}")
def delete_vitals(log_id: str, user: dict = Depends(current_user)):
    log = db.get("health_logs", log_id)
    scope = scope_of(user)
    if not log or (scope and log["caregiver_id"] != scope):
        raise HTTPException(status_code=404, detail="Reading not found.")
    db.delete("health_logs", ids=[log_id])
    return {"ok": True}


# ── Dashboard ────────────────────────────────────────────────────────────────────────

def _daily_risk(logs: list[dict], days: int = 30) -> list[dict]:
    buckets: dict[str, list[float]] = defaultdict(list)
    for l in logs:
        if l["risk_score"] is not None and l["timestamp"]:
            buckets[l["timestamp"][:10]].append(l["risk_score"])
    if not buckets:
        return []
    end = datetime.strptime(max(buckets), "%Y-%m-%d")
    start = max(datetime.strptime(min(buckets), "%Y-%m-%d"), end - timedelta(days=days - 1))
    out, d = [], start
    while d <= end:
        key = d.strftime("%Y-%m-%d")
        vals = buckets.get(key, [])
        out.append({"date": key, "avg": round(sum(vals) / len(vals), 1) if vals else None,
                    "max": max(vals) if vals else None, "count": len(vals)})
        d += timedelta(days=1)
    return out


@router.get("/dashboard")
def dashboard(user: dict = Depends(current_user)):
    scope = scope_of(user)
    patients = repo.list_patients(scope)
    logs = repo.list_logs(scope)
    interventions = repo.list_interventions(scope)
    names = {p["patient_id"]: p["full_name"] for p in patients}
    roll = repo.patient_rollup(patients, logs)
    anomalies = ml_engine.detect_anomalies(logs[:500])

    week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    attention = sorted([r for r in roll if r["last_risk_label"] in ("High Risk", "Moderate Risk")],
                       key=lambda r: -(r["last_risk_score"] or 0))
    monitored = [r for r in roll if r["log_count"]]
    scores = [r["health_score"] for r in monitored if r["health_score"] is not None]

    return {
        "stats": {
            "patients": len(patients),
            "monitored": len(monitored),
            "logs": len(logs),
            "logs_week": sum(1 for l in logs if (l["timestamp"] or "") >= week_ago),
            "high_risk_patients": sum(1 for r in roll if r["last_risk_label"] == "High Risk"),
            "open_interventions": sum(1 for i in interventions if i["status"] in ("Active", "Pending")),
            "interventions": len(interventions),
            "avg_health_score": round(sum(scores) / len(scores), 1) if scores else None,
            "anomalies": len(anomalies),
        },
        "risk_trend": _daily_risk(logs),
        "risk_distribution": {k: sum(1 for l in logs if l["risk_label"] == k) for k in ml_engine.RISK_LABELS},
        "attention": attention[:6],
        "anomalies": [{**l, "patient_name": names.get(l["patient_id"], l["patient_id"])}
                      for l in logs if l["log_id"] in anomalies][:5],
        "recent_logs": [{**l, "patient_name": names.get(l["patient_id"], l["patient_id"])} for l in logs[:8]],
        "recent_interventions": [{**i, "patient_name": names.get(i["patient_id"], i["patient_id"])}
                                 for i in interventions[:6]],
        "comparison": sorted([{"name": r["full_name"], "patient_id": r["patient_id"],
                               "health_score": r["health_score"]} for r in monitored],
                             key=lambda r: r["health_score"] if r["health_score"] is not None else 999)[:12],
    }


# ── Analytics ────────────────────────────────────────────────────────────────────────

@router.get("/analytics/anomalies")
def anomalies(user: dict = Depends(current_user)):
    scope = scope_of(user)
    logs = repo.list_logs(scope, limit=1000)
    ids = ml_engine.detect_anomalies(logs)
    names = _names(scope)
    flagged = [{**l, "patient_name": names.get(l["patient_id"], l["patient_id"]),
                "triggers": ml_engine.generate_risk_triggers(l)} for l in logs if l["log_id"] in ids]
    return {"analyzed": len(logs), "anomalies": flagged,
            "rate": round(len(flagged) / len(logs) * 100, 1) if logs else 0,
            "enough_data": len(logs) >= 8}


@router.get("/analytics/population")
def population(user: dict = Depends(current_user)):
    scope = scope_of(user)
    patients = repo.list_patients(scope)
    logs = repo.list_logs(scope)
    age_bands = {"0-17": 0, "18-39": 0, "40-59": 0, "60-74": 0, "75+": 0}
    genders: dict[str, int] = defaultdict(int)
    conditions: dict[str, int] = defaultdict(int)
    for p in patients:
        a = p["age"] or 0
        band = "0-17" if a < 18 else "18-39" if a < 40 else "40-59" if a < 60 else "60-74" if a < 75 else "75+"
        age_bands[band] += 1
        genders[p["gender"] or "Unspecified"] += 1
        for c in (p["conditions"] or "").split(","):
            c = c.strip().title()
            if c:
                conditions[c] += 1
    top_conditions = sorted(conditions.items(), key=lambda kv: -kv[1])[:10]
    return {"patients": len(patients), "logs": len(logs), "age_bands": age_bands,
            "genders": dict(genders), "conditions": [{"name": k, "count": v} for k, v in top_conditions],
            "risk_trend": _daily_risk(logs, 60),
            "risk_distribution": {k: sum(1 for l in logs if l["risk_label"] == k) for k in ml_engine.RISK_LABELS}}


# ── Interventions ────────────────────────────────────────────────────────────────────

@router.get("/interventions")
def interventions(status: str = "", patient_id: str | None = None, user: dict = Depends(current_user)):
    scope = scope_of(user)
    items = repo.list_interventions(scope, patient_id)
    if status:
        items = [i for i in items if i["status"] == status]
    names = _names(scope)
    return [{**i, "patient_name": names.get(i["patient_id"], i["patient_id"])} for i in items]


@router.patch("/interventions/{iid}")
def update_intervention(iid: str, body: StatusIn, user: dict = Depends(current_user)):
    if body.status not in repo.INTERVENTION_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    item = repo.get_intervention(scope_of(user), iid)
    item["status"] = body.status
    return db.upsert("interventions", item)


# ── Exports & reports ────────────────────────────────────────────────────────────────

EXPORTABLE = {"patients", "health_logs", "interventions", "care_plans", "users"}


@router.get("/export/{kind}.xlsx")
def export(kind: str, user: dict = Depends(current_user)):
    scope = scope_of(user)
    if kind == "all":
        kinds = ["patients", "health_logs", "interventions", "care_plans"] + (["users"] if scope is None else [])
    elif kind in EXPORTABLE:
        kinds = [kind]
    else:
        raise HTTPException(status_code=404, detail="Unknown export.")
    if "users" in kinds and scope is not None:
        raise HTTPException(status_code=403, detail="Administrator access required.")
    sheets = {}
    for k in kinds:
        records = db.find(k) if k == "users" else db.find(k, caregiver_id=scope)
        sheets[k.replace("_", " ").title()] = data_io.export_collection(k, records)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    return Response(data_io.to_excel(sheets), media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="healthguard_{kind}_{stamp}.xlsx"'})


@router.get("/reports/patient/{patient_id}.pdf")
def patient_pdf(patient_id: str, user: dict = Depends(current_user)):
    patient = repo.get_patient(scope_of(user), patient_id)
    pdf = reports.patient_report(patient, repo.list_logs(None, patient_id), repo.latest_care_plan(patient_id),
                                 repo.list_interventions(None, patient_id), user["full_name"])
    fname = f"{patient['full_name'].replace(' ', '_')}_report.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{fname}"'})


@router.get("/reports/summary.pdf")
def summary_pdf(user: dict = Depends(current_user)):
    scope = scope_of(user)
    logs = repo.list_logs(scope)
    pdf = reports.summary_report(user, repo.list_patients(scope), logs, repo.list_interventions(scope),
                                 ml_engine.detect_anomalies(logs[:1000]))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="healthguard_summary.pdf"'})


# ── Admin ────────────────────────────────────────────────────────────────────────────

@router.get("/admin/overview")
def admin_overview(_: dict = Depends(admin_required)):
    users = db.find("users")
    patients = db.find("patients")
    per_owner: dict[str, int] = defaultdict(int)
    for p in patients:
        per_owner[p["caregiver_id"]] += 1
    return {
        "counts": {"users": len(users), "patients": len(patients), "health_logs": db.count("health_logs"),
                   "interventions": db.count("interventions"), "care_plans": db.count("care_plans")},
        "users": sorted([{**repo.public_user(u), "patients": per_owner.get(u["user_id"], 0)} for u in users],
                        key=lambda u: u["created_at"] or "", reverse=True),
        "unassigned_patients": sum(n for cid, n in per_owner.items()
                                   if cid not in {u["user_id"] for u in users}),
        "semantic_search": db.semantic_available(),
    }


@router.delete("/admin/users/{user_id}")
def admin_delete_user(user_id: str, _: dict = Depends(admin_required)):
    if not db.get("users", user_id):
        raise HTTPException(status_code=404, detail="User not found.")
    db.delete("users", ids=[user_id])
    return {"ok": True}
