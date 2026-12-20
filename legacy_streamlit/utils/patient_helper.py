"""
utils/patient_helper.py
Shared helper: builds the "Name — Phone" label used in every patient selectbox.
Import this in each page instead of building patient_map manually.
"""

import math
import pandas as pd


def _safe_contact(val) -> str:
    """Return contact string or empty string if NaN/None."""
    if val is None:
        return ""
    try:
        if math.isnan(float(val)):
            return ""
    except (TypeError, ValueError):
        pass
    v = str(val).strip()
    return v if v.lower() not in ("nan", "none", "") else ""


def patient_label(row) -> str:
    """
    Build a display label: 'Full Name  —  +91-XXXXXXXXXX'
    Falls back to just the name if no contact is available.
    """
    name    = str(row.get("full_name", "Unknown")).strip()
    contact = _safe_contact(row.get("contact", ""))
    if contact:
        return f"{name}  —  {contact}"
    return name


def build_patient_map(patients_df: pd.DataFrame) -> dict:
    """
    Returns {label: patient_id} dict for use in st.selectbox.
    Label format: 'Full Name  —  Phone'
    Handles duplicate names by appending patient_id if needed.
    """
    seen_labels: dict[str, int] = {}
    mapping: dict[str, str] = {}

    for _, row in patients_df.iterrows():
        base = patient_label(row)
        pid  = str(row["patient_id"])

        # If label already used (truly duplicate name+phone), suffix with ID
        if base in seen_labels:
            label = f"{base}  [{pid}]"
        else:
            label = base

        seen_labels[base] = seen_labels.get(base, 0) + 1
        mapping[label] = pid

    return mapping
