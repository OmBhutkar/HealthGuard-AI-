"""
Smart patient import from arbitrary spreadsheets (Excel / CSV / TSV).

- Picks the best sheet and detects the header row (it need not be the first row).
- Maps columns with fuzzy rules (e.g. "Patient Name", "Mobile No.", "DOB", "Diagnosis", "BP").
- Optionally asks the LLM to map columns the rules could not recognise.
- Combines first/last name, derives age from date of birth, joins address/city/state.
- Imports vital-sign columns (HR, BP "120/80", temp °F/°C, SpO2, glucose mg/dL or mmol/L...)
  as health readings, scored with the risk model.
- The user can review/override the mapping before committing.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import re
from datetime import date, datetime

import pandas as pd

from app import db
from app.services import ml_engine

log = logging.getLogger("healthguard.importer")

# field -> (label, group)
FIELDS: dict[str, tuple[str, str]] = {
    "full_name": ("Full name", "patient"), "first_name": ("First name", "patient"),
    "last_name": ("Last name", "patient"), "patient_id": ("Patient ID", "patient"),
    "age": ("Age", "patient"), "dob": ("Date of birth", "patient"), "gender": ("Gender", "patient"),
    "contact": ("Phone", "patient"), "emergency_contact": ("Emergency contact", "patient"),
    "address": ("Address", "patient"), "city": ("City", "patient"), "state": ("State", "patient"),
    "conditions": ("Conditions / diagnosis", "patient"), "medications": ("Medications", "patient"),
    "registered_at": ("Registration date", "patient"),
    "reading_date": ("Reading date", "vitals"), "heart_rate": ("Heart rate", "vitals"),
    "blood_pressure": ("Blood pressure (120/80)", "vitals"), "blood_pressure_sys": ("Systolic BP", "vitals"),
    "blood_pressure_dia": ("Diastolic BP", "vitals"), "temperature": ("Temperature", "vitals"),
    "oxygen_saturation": ("SpO₂", "vitals"), "glucose_level": ("Glucose", "vitals"),
    "weight": ("Weight", "vitals"), "pain_level": ("Pain level", "vitals"), "notes": ("Notes", "vitals"),
}

# Ordered: earlier rules win (e.g. emergency before phone, first/last before generic name).
RULES: list[tuple[str, str]] = [
    ("emergency_contact", r"emergency|guardian|next_?of_?kin|\bkin\b|relative|attendant|caretaker"),
    ("patient_id", r"^(patient_?)?(id|no|number|code)$|^pid$|^mrn$|^uhid$|^reg(istration)?_?(no|id|number)$"),
    ("first_name", r"^(patient_?|client_?|member_?)?(first|given|f|fore)_?(name)?$|^fname$|^forename$"),
    ("last_name", r"^(patient_?|client_?|member_?)?(last|sur|family|l)_?name$|^lname$|^surname$|^(patient_?)?last$"),
    ("dob", r"dob|^d_?o_?b$|date_?of_?birth|birth_?date|^born|birthday"),
    ("reading_date", r"(reading|visit|record(ed)?|measure(d|ment)?|check(ed)?|vitals?|log)_?(date|time|on|at)|^timestamp$|^date_?time$"),
    ("registered_at", r"regist|admi(t|ssion)|enrol|joined|onboard|created"),
    ("blood_pressure_sys", r"systolic|^sbp$|bp_?(sys|s|high|upper)\b|sys_?bp"),
    ("blood_pressure_dia", r"diastolic|^dbp$|bp_?(dia|d|low|lower)\b|dia_?bp"),
    ("blood_pressure", r"blood_?pressure|^bp$|^b_?p$|bp_?(mmhg|reading)"),
    ("heart_rate", r"heart|pulse|^hr$|^bpm$|^hr_"),
    ("oxygen_saturation", r"spo2|sp_?o2|oxygen|^o2|saturation|^sats?$"),
    ("temperature", r"temp|fever|^t$"),
    ("glucose_level", r"glucose|sugar|^rbs$|^fbs$|^ppbs$|^bgl$|^bsl$"),
    ("weight", r"weight|^wt$|^kg$|body_?mass"),
    ("pain_level", r"pain"),
    ("gender", r"gender|^sex$|^m_?f$"),
    ("age", r"^age|_age$|^years?$|age_?(yrs|years)"),
    ("contact", r"phone|mobile|contact|^tel|cell|whats_?app|^mob"),
    ("city", r"^city$|town|district|village"),
    ("state", r"^state$|province|region"),
    ("address", r"address|location|residence|locality|^area$|^addr|pincode|^place$"),
    ("medications", r"medic(at|in)|drug|prescri|^rx$|tablet|^meds?$|treatment"),
    ("conditions", r"condition|diagnos|disease|illness|problem|comorbid|history|ailment|disorder|chronic|complaint|^dx$"),
    ("notes", r"note|remark|comment|observation|symptom"),
    ("full_name", r"name|^patient$|^person$|^client$"),
]

VITAL_KEYS = ["heart_rate", "blood_pressure_sys", "blood_pressure_dia", "temperature",
              "oxygen_saturation", "glucose_level", "weight", "pain_level"]
MAX_ROWS = 20000


def _norm(h) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def auto_map(columns: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for field, pattern in RULES:
        if field in mapping:
            continue
        rx = re.compile(pattern)
        for col in columns:
            if col in used or not str(col).strip() or str(col).startswith("Unnamed"):
                continue
            if rx.search(_norm(col)):
                mapping[field] = col
                used.add(col)
                break
    return mapping


# ── Reading files ────────────────────────────────────────────────────────────────────

def _read_raw(filename: str, content: bytes) -> dict[str, pd.DataFrame]:
    """Returns {sheet_name: DataFrame without header}."""
    name = filename.lower()
    if name.endswith((".csv", ".tsv", ".txt")):
        for enc in ("utf-8-sig", "utf-16", "latin-1"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError("Could not decode the file. Save it as UTF-8 CSV and try again.")
        lines = [l for l in text.splitlines() if l.strip()][:50]
        if not lines:
            raise ValueError("The file is empty.")
        # Pick the delimiter that appears most often on the most lines (robust to title rows)
        delim = max([",", ";", "\t", "|"], key=lambda d: sorted(l.count(d) for l in lines)[len(lines) // 2] * 1000
                    + sum(l.count(d) for l in lines))
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
        width = max((len(r) for r in rows), default=0)
        df = pd.DataFrame([r + [None] * (width - len(r)) for r in rows if any(c.strip() for c in r)])
        df = df.replace({"": None})
        return {"Sheet1": df}
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, header=None, dtype=object)
        return {str(k): v for k, v in sheets.items()}
    raise ValueError("Unsupported file type. Upload .xlsx, .xls, .csv or .tsv.")


def _frame_with_header(raw: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    """Find the header row in the first 20 rows. Returns (df, header_row_index, score)."""
    raw = raw.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    if raw.empty:
        return pd.DataFrame(), 0, 0
    best_row, best_score = 0, -1
    for i in range(min(20, len(raw))):
        cells = [str(c).strip() for c in raw.iloc[i].tolist() if pd.notna(c) and str(c).strip()]
        if not cells:
            continue
        texty = sum(1 for c in cells if not re.fullmatch(r"[\d.,/:\- ]+", c))
        score = len(auto_map(cells)) * 3 + texty
        if score > best_score:
            best_row, best_score = i, score
    header = []
    seen: dict[str, int] = {}
    for j, c in enumerate(raw.iloc[best_row].tolist()):
        h = str(c).strip() if pd.notna(c) and str(c).strip() else f"Column {j + 1}"
        if h in seen:
            seen[h] += 1
            h = f"{h} ({seen[h]})"
        else:
            seen[h] = 1
        header.append(h)
    df = raw.iloc[best_row + 1:].copy()
    df.columns = header
    df = df.dropna(how="all").reset_index(drop=True)
    return df.head(MAX_ROWS), best_row, len(auto_map(header))


def load(filename: str, content: bytes, sheet: str | None = None) -> dict:
    sheets = _read_raw(filename, content)
    if not sheets:
        raise ValueError("The file has no sheets.")
    parsed = {name: _frame_with_header(df) for name, df in sheets.items()}
    if sheet and sheet in parsed:
        chosen = sheet
    else:  # sheet with most recognised columns, then most rows
        chosen = max(parsed, key=lambda n: (parsed[n][2], len(parsed[n][0])))
    df, header_row, _ = parsed[chosen]
    if df.empty:
        raise ValueError("No data rows were found in this file.")
    return {"df": df, "sheet": chosen, "sheets": list(sheets), "header_row": header_row + 1}


# ── AI-assisted mapping ──────────────────────────────────────────────────────────────

def ai_map(columns: list[str], sample: list[dict], current: dict[str, str]) -> dict[str, str]:
    from app.services import ai
    unmapped_fields = [f for f in FIELDS if f not in current]
    free_cols = [c for c in columns if c not in current.values()]
    if not free_cols or not unmapped_fields:
        return {}
    prompt = f"""Map spreadsheet columns to a home-healthcare patient schema.
Target fields: {json.dumps({f: FIELDS[f][0] for f in unmapped_fields})}
Unmapped columns: {json.dumps(free_cols)}
Sample rows: {json.dumps(sample[:4], default=str)[:3000]}
Return JSON {{"mapping": {{"<target field>": "<exact column name>"}}}} — only confident matches,
each column used at most once. Omit fields with no matching column."""
    try:
        data = ai._json([{"role": "user", "content": prompt}], max_tokens=1200, fast=True)
    except Exception as exc:  # AI is optional here
        log.info("AI column mapping unavailable: %s", exc)
        return {}
    out, used = {}, set(current.values())
    for f, c in (data.get("mapping") or {}).items():
        if f in unmapped_fields and c in free_cols and c not in used:
            out[f] = c
            used.add(c)
    return out


# ── Value parsing ────────────────────────────────────────────────────────────────────

def _s(v) -> str:
    if v is None or (isinstance(v, float) and v != v):
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)  # phone numbers stored as numbers
    if isinstance(v, (datetime, pd.Timestamp)):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    return "" if s.lower() in ("nan", "none", "nat", "null", "n/a", "na", "-") else s


def _num(v) -> float | None:
    s = _s(v).replace(",", ".")
    m = re.search(r"-?\d+(\.\d+)?", s)
    return float(m.group()) if m else None


def _date(v) -> datetime | None:
    if v is None or _s(v) == "":
        return None
    if isinstance(v, (datetime, pd.Timestamp)):
        return pd.Timestamp(v).to_pydatetime()
    if isinstance(v, (int, float)) and 10000 < float(v) < 80000:  # Excel serial date
        return datetime(1899, 12, 30) + pd.Timedelta(days=float(v))
    try:
        d = pd.to_datetime(_s(v), dayfirst=True, errors="coerce")
        return None if pd.isna(d) else d.to_pydatetime()
    except (ValueError, TypeError):
        return None


def _gender(v) -> str:
    g = _s(v).lower()
    if g in ("m", "male", "man", "boy", "mr"):
        return "Male"
    if g in ("f", "female", "woman", "girl", "mrs", "ms"):
        return "Female"
    return "Other" if g else ""


def _age(row: dict, m: dict) -> int | None:
    if "age" in m:
        a = _num(row.get(m["age"]))
        if a is not None and 0 <= a < 130:
            return int(a)
    if "dob" in m:
        d = _date(row.get(m["dob"]))
        if d:
            t = date.today()
            a = t.year - d.year - ((t.month, t.day) < (d.month, d.day))
            if 0 <= a < 130:
                return a
    return None


def _vitals(row: dict, m: dict) -> dict:
    v: dict[str, float | None] = {k: _num(row.get(m[k])) if k in m else None for k in VITAL_KEYS}
    if "blood_pressure" in m and (v["blood_pressure_sys"] is None or v["blood_pressure_dia"] is None):
        bp = re.findall(r"\d{2,3}", _s(row.get(m["blood_pressure"])))
        if len(bp) >= 2:
            v["blood_pressure_sys"], v["blood_pressure_dia"] = float(bp[0]), float(bp[1])
    if v["temperature"] is not None and v["temperature"] > 50:      # Fahrenheit
        v["temperature"] = round((v["temperature"] - 32) * 5 / 9, 1)
    if v["glucose_level"] is not None and 0 < v["glucose_level"] < 35:  # mmol/L
        v["glucose_level"] = round(v["glucose_level"] * 18)
    if v["oxygen_saturation"] is not None and 0 < v["oxygen_saturation"] <= 1:  # 0.97 -> 97
        v["oxygen_saturation"] = round(v["oxygen_saturation"] * 100)
    bounds = {"heart_rate": (20, 260), "blood_pressure_sys": (50, 260), "blood_pressure_dia": (30, 180),
              "temperature": (30, 44), "oxygen_saturation": (50, 100), "glucose_level": (20, 700),
              "weight": (1, 350), "pain_level": (0, 10)}
    for k, (lo, hi) in bounds.items():
        if v[k] is not None and not lo <= v[k] <= hi:
            v[k] = None
    return v


def transform_row(row: dict, m: dict) -> dict:
    name = _s(row.get(m["full_name"])) if "full_name" in m else ""
    if not name:
        name = " ".join(x for x in (_s(row.get(m.get("first_name"))) if "first_name" in m else "",
                                    _s(row.get(m.get("last_name"))) if "last_name" in m else "") if x)
    addr = ", ".join(dict.fromkeys(x for x in (_s(row.get(m[k])) if k in m else "" for k in ("address", "city", "state")) if x))
    reg = _date(row.get(m["registered_at"])) if "registered_at" in m else None
    when = _date(row.get(m["reading_date"])) if "reading_date" in m else None
    return {
        "patient_id": _s(row.get(m["patient_id"])) if "patient_id" in m else "",
        "full_name": re.sub(r"\s+", " ", name).strip().title() if name.isupper() or name.islower() else re.sub(r"\s+", " ", name).strip(),
        "age": _age(row, m),
        "gender": _gender(row.get(m["gender"])) if "gender" in m else "",
        "contact": _s(row.get(m["contact"])) if "contact" in m else "",
        "emergency_contact": _s(row.get(m["emergency_contact"])) if "emergency_contact" in m else "",
        "address": addr,
        "conditions": _s(row.get(m["conditions"])) if "conditions" in m else "",
        "medications": _s(row.get(m["medications"])) if "medications" in m else "",
        "registered_at": reg.strftime("%Y-%m-%d %H:%M:%S") if reg else "",
        "vitals": _vitals(row, m),
        "reading_at": when.strftime("%Y-%m-%d %H:%M:%S") if when else "",
        "notes": _s(row.get(m["notes"])) if "notes" in m else "",
    }


def _has_name(m: dict) -> bool:
    return "full_name" in m or "first_name" in m or "last_name" in m


# ── Public API ───────────────────────────────────────────────────────────────────────

def preview(filename: str, content: bytes, sheet: str | None = None, use_ai: bool = True) -> dict:
    data = load(filename, content, sheet)
    df = data["df"]
    columns = [str(c) for c in df.columns]
    raw_sample = [{c: _s(v) for c, v in r.items()} for r in df.head(6).to_dict("records")]
    mapping = auto_map(columns)
    ai_fields: list[str] = []
    unmapped_cols = [c for c in columns if c not in mapping.values()]
    if use_ai and unmapped_cols and (not _has_name(mapping) or len(unmapped_cols) >= 2):
        extra = ai_map(columns, raw_sample, mapping)
        mapping.update(extra)
        ai_fields = list(extra)
    rows = df.to_dict("records")
    transformed = [transform_row(r, mapping) for r in rows[:6]]
    with_vitals = sum(1 for r in rows if sum(v is not None for v in transform_row(r, mapping)["vitals"].values()) >= 2) \
        if any(FIELDS[f][1] == "vitals" for f in mapping) else 0
    return {
        "sheet": data["sheet"], "sheets": data["sheets"], "header_row": data["header_row"],
        "rows": len(df), "columns": columns, "mapping": mapping, "ai_fields": ai_fields,
        "fields": {k: {"label": v[0], "group": v[1]} for k, v in FIELDS.items()},
        "sample": raw_sample,
        "parsed": [{k: r[k] for k in ("full_name", "age", "gender", "contact", "address", "conditions", "medications")}
                   | {"vitals": {k: v for k, v in r["vitals"].items() if v is not None}} for r in transformed],
        "rows_with_vitals": with_vitals,
        "ready": _has_name(mapping),
        "unmapped": [c for c in columns if c not in mapping.values()],
    }


def commit(filename: str, content: bytes, caregiver_id: str, mapping: dict[str, str] | None,
           sheet: str | None = None) -> dict:
    data = load(filename, content, sheet)
    df = data["df"]
    columns = set(map(str, df.columns))
    m = {f: c for f, c in (mapping or auto_map(list(columns))).items() if f in FIELDS and c in columns}
    if not _has_name(m):
        raise ValueError("Map at least one name column (full name, or first/last name).")

    existing = db.find("patients", caregiver_id=caregiver_id)
    by_key = {(p["full_name"].lower(), re.sub(r"\D", "", p["contact"] or "")): p for p in existing}
    all_ids = {p["patient_id"].upper() for p in db.find("patients")}
    next_n = int(db.next_id("patients")[1:])
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    new_patients, updated, logs, errors, skipped = [], 0, [], [], 0
    new_ids: set[str] = set()
    seen_logs: set[tuple] = set()
    for idx, row in enumerate(df.to_dict("records")):
        line = idx + data["header_row"] + 1
        r = transform_row(row, m)
        if not r["full_name"]:
            if any(_s(v) for v in row.values()):
                errors.append(f"Row {line}: no name — skipped")
            continue
        key = (r["full_name"].lower(), re.sub(r"\D", "", r["contact"]))
        patient = by_key.get(key)
        if patient is None:
            pid = r["patient_id"]
            if not pid or pid.upper() in all_ids:
                while f"P{next_n:04d}" in all_ids:
                    next_n += 1
                pid = f"P{next_n:04d}"
                next_n += 1
            all_ids.add(pid.upper())
            patient = {
                "patient_id": pid, "caregiver_id": caregiver_id, "full_name": r["full_name"], "age": r["age"],
                "gender": r["gender"], "contact": r["contact"], "address": r["address"],
                "conditions": r["conditions"], "medications": r["medications"],
                "emergency_contact": r["emergency_contact"], "registered_at": r["registered_at"] or now,
            }
            new_patients.append(patient)
            new_ids.add(pid)
            by_key[key] = patient
        else:
            # Fill blanks on an existing patient with new information from the file
            changed = False
            for f in ("age", "gender", "address", "conditions", "medications", "emergency_contact"):
                if not patient.get(f) and r.get(f):
                    patient[f] = r[f]
                    changed = True
            is_new = patient["patient_id"] in new_ids
            if changed and not is_new:
                db.upsert("patients", patient)
                updated += 1
            elif not is_new and sum(v is not None for v in r["vitals"].values()) < 2:
                skipped += 1

        vitals = r["vitals"]
        if sum(v is not None for v in vitals.values()) >= 2:
            ts = r["reading_at"] or now
            lk = (patient["patient_id"], ts, vitals["heart_rate"], vitals["blood_pressure_sys"])
            if lk in seen_logs:
                continue
            seen_logs.add(lk)
            score, label = ml_engine.compute_risk_score(vitals)
            logs.append({"patient_id": patient["patient_id"], "caregiver_id": caregiver_id, "timestamp": ts,
                         **vitals, "notes": r["notes"], "risk_score": score, "risk_label": label})

    if new_patients:
        db.upsert_many("patients", new_patients)
    if logs:
        existing_logs = {(l["patient_id"], l["timestamp"]) for l in db.find("health_logs", caregiver_id=caregiver_id)}
        logs = [l for l in logs if (l["patient_id"], l["timestamp"]) not in existing_logs]
        start = int(db.next_id("health_logs")[1:])
        for i, l in enumerate(logs):
            l["log_id"] = f"L{start + i:05d}"
        if logs:
            db.upsert_many("health_logs", logs)
    return {"imported": len(new_patients), "updated": updated, "readings": len(logs),
            "skipped": skipped, "errors": errors[:50], "error_count": len(errors), "sheet": data["sheet"]}
