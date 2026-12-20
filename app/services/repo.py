"""
Domain-level data access on top of the ChromaDB store, with per-caregiver scoping.

`scope` is a caregiver/user id that restricts results to that caregiver's patients,
or None for the super administrator (all records).
"""

from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException

from app import db
from app.services import ml_engine

TS_FMT = "%Y-%m-%d %H:%M:%S"


def now() -> str:
    return datetime.now().strftime(TS_FMT)


# ── Users ────────────────────────────────────────────────────────────────────────────

def find_user_by_login(login: str) -> dict | None:
    login_l = login.strip().lower()
    for u in db.find("users"):
        if u["username"].lower() == login_l or u["email"].lower() == login_l:
            return u
    return None


def username_or_email_taken(username: str, email: str, exclude_id: str | None = None) -> str | None:
    for u in db.find("users"):
        if u["user_id"] == exclude_id:
            continue
        if u["username"].lower() == username.strip().lower():
            return "That username is already taken."
        if email and u["email"].lower() == email.strip().lower():
            return "An account with that email already exists."
    return None


def public_user(u: dict) -> dict:
    return {k: v for k, v in u.items() if k != "password_hash"}


# ── Patients ─────────────────────────────────────────────────────────────────────────

def list_patients(scope: str | None) -> list[dict]:
    pts = db.find("patients", caregiver_id=scope)
    pts.sort(key=lambda p: (p["full_name"] or "").lower())
    return pts


def get_patient(scope: str | None, patient_id: str) -> dict:
    p = db.get("patients", patient_id)
    if not p or (scope is not None and p["caregiver_id"] != scope):
        raise HTTPException(status_code=404, detail="Patient not found.")
    return p


def delete_patient(patient_id: str) -> None:
    for name in ("health_logs", "interventions", "care_plans"):
        db.delete(name, patient_id=patient_id)
    db.delete("patients", ids=[patient_id])


def search_patients(scope: str | None, q: str) -> tuple[list[dict], str]:
    """Keyword match first; if few hits and semantic index is ready, blend in semantic results.
    Returns (patients, mode) where mode is 'keyword', 'semantic' or 'hybrid'."""
    patients = list_patients(scope)
    q = (q or "").strip()
    if not q:
        return patients, "all"
    terms = q.lower().split()

    def haystack(p: dict) -> str:
        return " ".join(str(p.get(k) or "") for k in (
            "patient_id", "full_name", "contact", "address", "conditions",
            "medications", "gender")).lower()

    keyword_hits = [p for p in patients if all(t in haystack(p) for t in terms)]
    if len(keyword_hits) >= 5 or not db.semantic_available():
        return keyword_hits, "keyword"

    by_id = {p["patient_id"]: p for p in patients}
    semantic = [(pid, s) for pid, s in db.semantic_search_patients(q, scope, limit=30)
                if pid in by_id and s >= 0.25]
    seen = {p["patient_id"] for p in keyword_hits}
    merged = list(keyword_hits)
    for pid, _ in semantic:
        if pid not in seen:
            merged.append(by_id[pid])
            seen.add(pid)
    mode = "semantic" if not keyword_hits and semantic else ("hybrid" if semantic else "keyword")
    return merged, mode


# ── Health logs ──────────────────────────────────────────────────────────────────────

VITAL_FIELDS = ["heart_rate", "blood_pressure_sys", "blood_pressure_dia", "temperature",
                "oxygen_saturation", "glucose_level", "weight", "pain_level"]


def add_health_log(patient: dict, author_id: str, vitals: dict, notes: str = "") -> dict:
    score, label = ml_engine.compute_risk_score(vitals)
    rec = {
        "patient_id": patient["patient_id"],
        "caregiver_id": patient["caregiver_id"] or author_id,
        "timestamp": now(),
        **{k: vitals.get(k) for k in VITAL_FIELDS},
        "notes": notes,
        "risk_score": score,
        "risk_label": label,
    }
    return db.insert("health_logs", rec)


def list_logs(scope: str | None, patient_id: str | None = None, limit: int | None = None) -> list[dict]:
    """Newest first."""
    logs = db.find("health_logs", caregiver_id=scope, patient_id=patient_id)
    logs.sort(key=lambda l: l["timestamp"] or "", reverse=True)
    return logs[:limit] if limit else logs


# ── Interventions ────────────────────────────────────────────────────────────────────

INTERVENTION_STATUSES = ["Pending", "Active", "Resolved"]


def add_intervention(patient: dict, trigger: str, recommendation: str, status: str = "Active") -> dict:
    return db.insert("interventions", {
        "patient_id": patient["patient_id"],
        "caregiver_id": patient["caregiver_id"],
        "timestamp": now(),
        "trigger": trigger,
        "recommendation": recommendation,
        "status": status,
    })


def list_interventions(scope: str | None, patient_id: str | None = None) -> list[dict]:
    items = db.find("interventions", caregiver_id=scope, patient_id=patient_id)
    items.sort(key=lambda i: i["timestamp"] or "", reverse=True)
    return items


def get_intervention(scope: str | None, iid: str) -> dict:
    it = db.get("interventions", iid)
    if not it or (scope is not None and it["caregiver_id"] != scope):
        raise HTTPException(status_code=404, detail="Intervention not found.")
    return it


# ── Care plans ───────────────────────────────────────────────────────────────────────

def save_care_plan(patient: dict, plan: dict, risk_label: str, risk_score: float) -> dict:
    return db.insert("care_plans", {
        "patient_id": patient["patient_id"],
        "caregiver_id": patient["caregiver_id"],
        "created_at": now(),
        "risk_label": risk_label,
        "risk_score": risk_score,
        **plan,
    })


def list_care_plans(scope: str | None, patient_id: str | None = None) -> list[dict]:
    plans = db.find("care_plans", caregiver_id=scope, patient_id=patient_id)
    plans.sort(key=lambda p: p["created_at"] or "", reverse=True)
    return plans


def latest_care_plan(patient_id: str) -> dict | None:
    plans = list_care_plans(None, patient_id)
    return plans[0] if plans else None


# ── Aggregates ───────────────────────────────────────────────────────────────────────

def patient_rollup(patients: list[dict], logs: list[dict]) -> list[dict]:
    """Attach latest reading, health score and log counts to each patient."""
    by_pid: dict[str, list[dict]] = {}
    for l in logs:
        by_pid.setdefault(l["patient_id"], []).append(l)
    out = []
    for p in patients:
        plogs = by_pid.get(p["patient_id"], [])
        latest = max(plogs, key=lambda l: l["timestamp"] or "") if plogs else None
        out.append({
            **p,
            "health_score": ml_engine.health_score(plogs),
            "log_count": len(plogs),
            "high_risk_count": sum(1 for l in plogs if l["risk_label"] == "High Risk"),
            "last_log_at": latest["timestamp"] if latest else None,
            "last_risk_label": latest["risk_label"] if latest else None,
            "last_risk_score": latest["risk_score"] if latest else None,
        })
    return out
