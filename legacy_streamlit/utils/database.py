"""
utils/database.py
Handles all Excel-based data storage: users, patient records, health logs, interventions.
"""

import os
import pandas as pd
import bcrypt
from datetime import datetime

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
USERS_FILE = os.path.join(DB_DIR, "users.xlsx")
PATIENTS_FILE = os.path.join(DB_DIR, "patients.xlsx")
HEALTH_LOGS_FILE = os.path.join(DB_DIR, "health_logs.xlsx")
INTERVENTIONS_FILE = os.path.join(DB_DIR, "interventions.xlsx")
CARE_PLANS_FILE = os.path.join(DB_DIR, "care_plans.xlsx")


def _ensure_db():
    os.makedirs(DB_DIR, exist_ok=True)

    if not os.path.exists(USERS_FILE):
        df = pd.DataFrame(columns=[
            "user_id", "username", "email", "password_hash",
            "full_name", "role", "created_at", "last_login"
        ])
        df.to_excel(USERS_FILE, index=False)

    if not os.path.exists(PATIENTS_FILE):
        df = pd.DataFrame(columns=[
            "patient_id", "caregiver_id", "full_name", "age", "gender",
            "contact", "address", "conditions", "medications",
            "emergency_contact", "registered_at"
        ])
        df.to_excel(PATIENTS_FILE, index=False)

    if not os.path.exists(HEALTH_LOGS_FILE):
        df = pd.DataFrame(columns=[
            "log_id", "patient_id", "caregiver_id", "timestamp",
            "heart_rate", "blood_pressure_sys", "blood_pressure_dia",
            "temperature", "oxygen_saturation", "glucose_level",
            "weight", "pain_level", "notes", "risk_score", "risk_label"
        ])
        df.to_excel(HEALTH_LOGS_FILE, index=False)

    if not os.path.exists(INTERVENTIONS_FILE):
        df = pd.DataFrame(columns=[
            "intervention_id", "patient_id", "caregiver_id",
            "timestamp", "trigger", "recommendation", "status"
        ])
        df.to_excel(INTERVENTIONS_FILE, index=False)

    if not os.path.exists(CARE_PLANS_FILE):
        df = pd.DataFrame(columns=[
            "plan_id", "patient_id", "caregiver_id", "created_at",
            "diagnosis", "goals", "medications", "diet",
            "exercise", "monitoring", "follow_up", "ai_notes"
        ])
        df.to_excel(CARE_PLANS_FILE, index=False)


# ── USER MANAGEMENT ──────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def register_user(username, email, password, full_name, role="Caregiver"):
    _ensure_db()
    df = pd.read_excel(USERS_FILE)
    if username in df["username"].values or email in df["email"].values:
        return False, "Username or email already exists."
    uid = f"U{len(df)+1:04d}"
    new_row = {
        "user_id": uid,
        "username": username,
        "email": email,
        "password_hash": hash_password(password),
        "full_name": full_name,
        "role": role,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "last_login": ""
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_excel(USERS_FILE, index=False)
    return True, uid


def login_user(username, password):
    _ensure_db()
    df = pd.read_excel(USERS_FILE)
    row = df[df["username"] == username]
    if row.empty:
        return False, None
    user = row.iloc[0]
    if not verify_password(password, user["password_hash"]):
        return False, None
    df.loc[df["username"] == username, "last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    df.to_excel(USERS_FILE, index=False)
    return True, user.to_dict()


def get_all_users():
    _ensure_db()
    df = pd.read_excel(USERS_FILE)
    return df.drop(columns=["password_hash"], errors="ignore")


# ── PATIENT MANAGEMENT ───────────────────────────────────────────────────────

def add_patient(caregiver_id, full_name, age, gender, contact, address,
                conditions, medications, emergency_contact):
    _ensure_db()
    df = pd.read_excel(PATIENTS_FILE)
    pid = f"P{len(df)+1:04d}"
    new_row = {
        "patient_id": pid,
        "caregiver_id": caregiver_id,
        "full_name": full_name,
        "age": age,
        "gender": gender,
        "contact": contact,
        "address": address,
        "conditions": conditions,
        "medications": medications,
        "emergency_contact": emergency_contact,
        "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_excel(PATIENTS_FILE, index=False)
    return pid


def get_patients(caregiver_id=None):
    _ensure_db()
    df = pd.read_excel(PATIENTS_FILE)
    if caregiver_id:
        df = df[df["caregiver_id"] == caregiver_id]
    return df


def get_patient_by_id(patient_id):
    _ensure_db()
    df = pd.read_excel(PATIENTS_FILE)
    row = df[df["patient_id"] == patient_id]
    return row.iloc[0].to_dict() if not row.empty else None


# ── HEALTH LOGS ───────────────────────────────────────────────────────────────

def add_health_log(patient_id, caregiver_id, vitals: dict, risk_score, risk_label):
    _ensure_db()
    df = pd.read_excel(HEALTH_LOGS_FILE)
    lid = f"L{len(df)+1:05d}"
    new_row = {
        "log_id": lid,
        "patient_id": patient_id,
        "caregiver_id": caregiver_id,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        **vitals,
        "risk_score": risk_score,
        "risk_label": risk_label
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_excel(HEALTH_LOGS_FILE, index=False)
    return lid


def get_health_logs(patient_id=None, caregiver_id=None, limit=50):
    _ensure_db()
    df = pd.read_excel(HEALTH_LOGS_FILE)
    if patient_id:
        df = df[df["patient_id"] == patient_id]
    if caregiver_id:
        df = df[df["caregiver_id"] == caregiver_id]
    return df.tail(limit).sort_values("timestamp", ascending=False) if not df.empty else df


# ── INTERVENTIONS ─────────────────────────────────────────────────────────────

def add_intervention(patient_id, caregiver_id, trigger, recommendation, status="Pending"):
    _ensure_db()
    df = pd.read_excel(INTERVENTIONS_FILE)
    iid = f"I{len(df)+1:05d}"
    new_row = {
        "intervention_id": iid,
        "patient_id": patient_id,
        "caregiver_id": caregiver_id,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trigger": trigger,
        "recommendation": recommendation,
        "status": status
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_excel(INTERVENTIONS_FILE, index=False)
    return iid


def get_interventions(patient_id=None, caregiver_id=None):
    _ensure_db()
    df = pd.read_excel(INTERVENTIONS_FILE)
    if patient_id:
        df = df[df["patient_id"] == patient_id]
    if caregiver_id:
        df = df[df["caregiver_id"] == caregiver_id]
    return df.sort_values("timestamp", ascending=False) if not df.empty else df


# ── CARE PLANS ────────────────────────────────────────────────────────────────

def save_care_plan(patient_id, caregiver_id, plan: dict):
    _ensure_db()
    df = pd.read_excel(CARE_PLANS_FILE)
    # Remove old plan for same patient if exists
    df = df[df["patient_id"] != patient_id]
    plid = f"CP{len(df)+1:04d}"
    new_row = {
        "plan_id": plid,
        "patient_id": patient_id,
        "caregiver_id": caregiver_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        **plan
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_excel(CARE_PLANS_FILE, index=False)
    return plid


def get_care_plan(patient_id):
    _ensure_db()
    df = pd.read_excel(CARE_PLANS_FILE)
    row = df[df["patient_id"] == patient_id]
    return row.iloc[-1].to_dict() if not row.empty else None


def get_dashboard_stats(caregiver_id):
    _ensure_db()
    patients = get_patients(caregiver_id)
    logs = get_health_logs(caregiver_id=caregiver_id)
    interventions = get_interventions(caregiver_id=caregiver_id)
    high_risk = logs[logs["risk_label"] == "High Risk"] if not logs.empty else pd.DataFrame()
    return {
        "total_patients": len(patients),
        "total_logs": len(logs),
        "total_interventions": len(interventions),
        "high_risk_alerts": len(high_risk)
    }
