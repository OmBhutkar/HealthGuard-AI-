"""
Spreadsheet import/export and one-time migration of the legacy Excel database into ChromaDB.
"""

from __future__ import annotations

import io
import logging
from datetime import datetime

import pandas as pd

from app import db
from app.config import settings
from app.services import ml_engine

log = logging.getLogger("healthguard.data_io")

def _s(v, fallback: str = "") -> str:
    if v is None or (isinstance(v, float) and v != v):
        return fallback
    s = str(v).strip()
    return fallback if s.lower() in ("", "nan", "none", "nat") else s


def _norm_gender(v) -> str:
    g = _s(v).lower()
    if g in ("m", "male", "man"):
        return "Male"
    if g in ("f", "female", "woman"):
        return "Female"
    return "Other" if g else ""


def template_bytes() -> bytes:
    sample = pd.DataFrame([{
        "full_name": "John Doe", "age": 65, "gender": "Male", "contact": "+91 98765 43210",
        "address": "Mumbai, Maharashtra", "conditions": "Hypertension, Type 2 Diabetes",
        "medications": "Metformin 500mg, Amlodipine 5mg", "emergency_contact": "+91 98700 11111",
        "heart_rate": 78, "blood_pressure": "128/84", "temperature": 36.8, "spo2": 97,
        "glucose": 132, "weight": 68, "reading_date": "2026-12-20 09:30",
    }])
    guide = pd.DataFrame({"Tip": [
        "Only a name column is required. Any column names work — they are matched automatically.",
        "Age can come from an 'age' or 'date of birth' column.",
        "Vital-sign columns are optional; rows with 2+ vitals are imported as readings.",
        "BP can be one column ('120/80') or two (systolic, diastolic). °F and mmol/L are converted.",
        "Existing patients (same name + phone) are not duplicated; new readings are added to them.",
    ]})
    return to_excel({"Patients": sample, "How to use": guide})


def to_excel(sheets: dict[str, pd.DataFrame | list[dict]]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, data in sheets.items():
            df = pd.DataFrame(data) if isinstance(data, list) else data
            df.to_excel(writer, sheet_name=name[:31], index=False)
            ws = writer.sheets[name[:31]]
            for col_cells in ws.columns:
                width = max((len(str(c.value or "")) for c in col_cells[:200]), default=8)
                ws.column_dimensions[col_cells[0].column_letter].width = min(max(width + 2, 10), 60)
    return buf.getvalue()


def export_collection(name: str, records: list[dict]) -> pd.DataFrame:
    cols = [c for c in db.SCHEMAS[name] if c != "password_hash"]
    df = pd.DataFrame(records, columns=list(db.SCHEMAS[name]))
    return df[cols]


# ── Legacy migration ─────────────────────────────────────────────────────────────────

LEGACY_FILES = {
    "users": "users.xlsx", "patients": "patients.xlsx", "health_logs": "health_logs.xlsx",
    "interventions": "interventions.xlsx", "care_plans": "care_plans.xlsx",
}


def migrate_legacy_excel() -> dict[str, int]:
    """Import data/*.xlsx from the Streamlit version once, when the Chroma store is empty."""
    if db.count("users") or db.count("patients"):
        return {}
    base = settings.legacy_excel_dir
    migrated: dict[str, int] = {}
    for name, fname in LEGACY_FILES.items():
        path = base / fname
        if not path.exists():
            continue
        try:
            df = pd.read_excel(path)
        except Exception as exc:
            log.warning("Could not read legacy %s: %s", path, exc)
            continue
        if df.empty:
            continue
        records = df.astype(object).where(df.notna(), None).to_dict("records")
        id_key = db.ID_FIELD[name]
        records = [r for r in records if r.get(id_key)]
        if name == "patients":
            for r in records:
                r["gender"] = _norm_gender(r.get("gender")) or r.get("gender")
        if name == "health_logs":
            # Recompute risk with the corrected scoring model
            for r in records:
                r["risk_score"], r["risk_label"] = ml_engine.compute_risk_score(r)
        records = _reassign_duplicate_ids(name, records, id_key)
        db.upsert_many(name, records)
        migrated[name] = len(records)
    if migrated:
        log.info("Migrated legacy Excel data into ChromaDB: %s", migrated)
    return migrated


def _reassign_duplicate_ids(name: str, records: list[dict], id_key: str) -> list[dict]:
    """The legacy app generated ids from row counts, so distinct records can share an id.
    Keep the first occurrence and give later ones a fresh, unique id."""
    prefix, width = db.ID_FORMAT[name]
    ids = {str(r[id_key]) for r in records}
    seen, n = set(), len(records)
    for r in records:
        rid = str(r[id_key])
        if rid in seen:
            n += 1
            while f"{prefix}{n:0{width}d}" in ids:
                n += 1
            new_id = f"{prefix}{n:0{width}d}"
            log.info("Legacy %s id %s duplicated; reassigned to %s", name, rid, new_id)
            r[id_key] = new_id
            ids.add(new_id)
            rid = new_id
        seen.add(rid)
    return records
