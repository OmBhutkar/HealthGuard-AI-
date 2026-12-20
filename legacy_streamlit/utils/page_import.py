"""
utils/page_import.py — Bulk Patient Import from Excel / CSV
Supports the HealthGuard AI standard column format and auto-maps common variants.
"""

import io
import streamlit as st
import pandas as pd
from datetime import datetime

from utils.database import get_patients, get_all_users, _ensure_db, PATIENTS_FILE
from utils.styles import section_header, info_card, alert_box, page_header
from utils.auth_helpers import get_caregiver_scope, is_super_admin


# ── Column aliases ─────────────────────────────────────────────────────────────
# Maps any reasonable header variant → our internal column name
_ALIAS = {
    # patient id
    "patient_id": "patient_id", "patientid": "patient_id", "pid": "patient_id",
    # name
    "full_name": "full_name", "fullname": "full_name", "name": "full_name",
    "patient_name": "full_name", "patientname": "full_name",
    # age
    "age": "age",
    # gender
    "gender": "gender", "sex": "gender",
    # contact / phone
    "contact": "contact", "phone": "contact", "mobile": "contact",
    "phone_number": "contact", "phonenumber": "contact",
    "contact_number": "contact", "contactnumber": "contact",
    # address
    "address": "address", "location": "address", "city": "address",
    # conditions
    "conditions": "conditions", "diagnosis": "conditions",
    "existing_conditions": "conditions", "medical_conditions": "conditions",
    "condition": "conditions",
    # medications
    "medications": "medications", "medication": "medications",
    "current_medications": "medications", "drugs": "medications",
    # emergency contact
    "emergency_contact": "emergency_contact", "emergencycontact": "emergency_contact",
    "emergency": "emergency_contact",
    # caregiver id (optional)
    "caregiver_id": "caregiver_id", "caregiverid": "caregiver_id",
    # registered date (optional)
    "registered_at": "registered_at", "registeredat": "registered_at",
    "registration_date": "registered_at",
}

_REQUIRED = ["full_name", "age"]
_OPTIONAL = ["gender", "contact", "address", "conditions",
             "medications", "emergency_contact"]


def _normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename columns using alias map (case-insensitive, strip spaces)."""
    renamed = {}
    for col in df.columns:
        key = col.strip().lower().replace(" ", "_")
        if key in _ALIAS:
            renamed[col] = _ALIAS[key]
    return df.rename(columns=renamed)


def _safe_str(val, fallback="") -> str:
    import math
    if val is None:
        return fallback
    try:
        if math.isnan(float(val)):
            return fallback
    except (TypeError, ValueError):
        pass
    v = str(val).strip()
    return v if v.lower() not in ("nan", "none", "") else fallback


def _import_rows(df: pd.DataFrame, caregiver_id: str) -> tuple[int, int, list]:
    """
    Merge records into patients.xlsx — isolated per caregiver.
    Returns (imported, skipped, errors).
    Deduplicates within the current user's patients only (by caregiver_id + full_name+contact).
    """
    _ensure_db()
    all_patients = pd.read_excel(PATIENTS_FILE)
    
    # Get only current user's existing patients for dedup checking
    user_existing = all_patients[all_patients["caregiver_id"] == caregiver_id] if caregiver_id in all_patients.get("caregiver_id", []) else pd.DataFrame()
    
    # Also get all patient IDs to ensure no duplicates across system
    all_pids = set(all_patients["patient_id"].astype(str).str.upper())
    
    # Existing names only within this user's data
    user_existing_names = set(
        (str(r["full_name"]).lower().strip() + "|" + str(r["contact"]).strip())
        for _, r in user_existing.iterrows()
    ) if not user_existing.empty else set()

    new_rows, skipped, errors = [], 0, []
    counter_start = len(all_patients)

    for idx, row in df.iterrows():
        name    = _safe_str(row.get("full_name"))
        contact = _safe_str(row.get("contact"))

        if not name:
            errors.append(f"Row {idx+2}: Missing full_name — skipped.")
            skipped += 1
            continue

        # Dedup check (only within current user's patients)
        dedup_key = name.lower() + "|" + contact
        if dedup_key in user_existing_names:
            skipped += 1
            continue

        # patient_id: use from file if present and not duplicate globally, else auto-generate
        file_pid = _safe_str(row.get("patient_id"))
        if file_pid and file_pid.upper() not in all_pids:
            pid = file_pid
        else:
            pid = f"P{counter_start + len(new_rows) + 1:04d}"

        all_pids.add(pid.upper())
        user_existing_names.add(dedup_key)

        try:
            age = int(float(row.get("age", 0) or 0))
        except (ValueError, TypeError):
            age = 0

        new_rows.append({
            "patient_id":        pid,
            "caregiver_id":      caregiver_id,  # Always assign to current user
            "full_name":         name,
            "age":               age,
            "gender":            _safe_str(row.get("gender"), "Other"),
            "contact":           contact,
            "address":           _safe_str(row.get("address")),
            "conditions":        _safe_str(row.get("conditions")),
            "medications":       _safe_str(row.get("medications")),
            "emergency_contact": _safe_str(row.get("emergency_contact")),
            "registered_at":     _safe_str(
                                     row.get("registered_at"),
                                     datetime.now().strftime("%Y-%m-%d")
                                 ),
        })

    if new_rows:
        new_df = pd.DataFrame(new_rows)
        merged = pd.concat([all_patients, new_df], ignore_index=True)
        merged.to_excel(PATIENTS_FILE, index=False)

    return len(new_rows), skipped, errors


# ── Template download ──────────────────────────────────────────────────────────
def _make_template() -> bytes:
    cols = ["full_name", "age", "gender", "contact", "address",
            "conditions", "medications", "emergency_contact"]
    sample = pd.DataFrame([{
        "full_name": "John Doe", "age": 65, "gender": "Male",
        "contact": "+91 98765 43210",
        "address": "Mumbai, Maharashtra",
        "conditions": "Hypertension, Diabetes",
        "medications": "Metformin 500mg, Amlodipine 5mg",
        "emergency_contact": "+91 98700 11111",
    }], columns=cols)
    buf = io.BytesIO()
    sample.to_excel(buf, index=False)
    return buf.getvalue()


# ── Main page ──────────────────────────────────────────────────────────────────
def show_import():
    user = st.session_state.user
    scope = get_caregiver_scope(user)
    uid = user["user_id"]
    if is_super_admin(user):
        users_df = get_all_users()
        if not users_df.empty:
            user_labels = {
                row["user_id"]: f"{row['full_name']} ({row['username']})"
                for _, row in users_df.iterrows()
            }
            uid = st.selectbox(
                "Assign imported patients to caregiver",
                list(user_labels.keys()),
                format_func=lambda x: user_labels[x],
                key="admin_import_caregiver",
            )

    st.markdown(page_header(
        "📥 Import Patient Records",
        "Bulk-import patients from an Excel or CSV file — they appear instantly in all dropdowns"
    ), unsafe_allow_html=True)

    # ── Stats banner ──────────────────────────────────────────────────────────
    existing = get_patients()          # all patients, no filter
    my_pats  = get_patients(uid)
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("📋 Total Patients (all)", len(existing))
    col_b.metric("👤 Your Patients", len(my_pats))
    col_c.metric("🏷️ Your Caregiver ID", uid)

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

    # ── Info card ─────────────────────────────────────────────────────────────
    st.markdown(info_card(
        "ℹ️  Your file must contain at least <b>full_name</b> and <b>age</b> columns. "
        "All other columns are optional. Column names are case-insensitive and spaces/underscores are flexible. "
        "Duplicate patients (same name + phone) are skipped automatically. Each user's imported data is isolated to their account.",
        "teal"
    ), unsafe_allow_html=True)

    # ── Template download ─────────────────────────────────────────────────────
    st.download_button(
        "⬇️ Download Excel Template",
        data=_make_template(),
        file_name="healthguard_patient_template.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="dl_template",
    )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(section_header("📂 Upload Patient File"), unsafe_allow_html=True)

    uploaded = st.file_uploader(
        "Choose Excel (.xlsx) or CSV file",
        type=["xlsx", "xls", "csv"],
        key="import_file_uploader",
        help="Supports .xlsx, .xls, .csv formats"
    )

    if uploaded is None:
        st.markdown("""
        <div style='text-align:center;padding:48px 0;color:#4A607A;'>
            <div style='font-size:3.5rem;margin-bottom:12px;'>📂</div>
            <div style='font-size:1rem;'>Upload an Excel or CSV file to preview and import patients</div>
            <div style='font-size:0.8rem;margin-top:6px;'>Supports .xlsx · .xls · .csv</div>
        </div>
        """, unsafe_allow_html=True)
        return

    # ── Read uploaded file ────────────────────────────────────────────────────
    try:
        if uploaded.name.endswith(".csv"):
            raw_df = pd.read_csv(uploaded)
        else:
            raw_df = pd.read_excel(uploaded)
    except Exception as e:
        st.error(f"❌ Could not read file: {e}")
        return

    df = _normalise_columns(raw_df)

    # Check required columns
    missing_req = [c for c in _REQUIRED if c not in df.columns]
    if missing_req:
        st.error(
            f"❌ Required column(s) not found: **{', '.join(missing_req)}**. "
            f"Please check your file headers. Got: {list(raw_df.columns)}"
        )
        return

    st.success(f"✅ File read successfully — **{len(df)} rows** detected.")

    # ── Preview ───────────────────────────────────────────────────────────────
    st.markdown(section_header("👁️ Preview (first 10 rows)"), unsafe_allow_html=True)

    preview_cols = [c for c in
        ["full_name", "age", "gender", "contact", "address",
         "conditions", "medications", "emergency_contact"]
        if c in df.columns]

    st.dataframe(
        df[preview_cols].head(10).reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )

    # ── Column mapping summary ────────────────────────────────────────────────
    with st.expander("🗺️ Column Mapping Summary", expanded=False):
        mapping_info = []
        for internal in ["full_name","age","gender","contact","address",
                         "conditions","medications","emergency_contact"]:
            status = "✅ Found" if internal in df.columns else "⚪ Not in file (will be blank)"
            mapping_info.append({"Field": internal.replace("_"," ").title(), "Status": status})
        st.dataframe(pd.DataFrame(mapping_info), use_container_width=True, hide_index=True)

    # ── Import options ────────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(section_header("⚙️ Import Options"), unsafe_allow_html=True)

    st.markdown(f"""
    <div style='background:rgba(0,229,195,0.08);border:1px solid rgba(0,229,195,0.2);
                border-radius:10px;padding:12px 16px;margin-bottom:12px;font-size:0.9rem;'>
        <div style='color:#00E5C3;font-weight:600;margin-bottom:6px;'>✨ Import Target</div>
        <div style='color:#B8DFE8;line-height:1.6;'>
            All imported patients will be assigned to your account (<b>Caregiver ID: {uid}</b>) 
            and remain isolated to your data. You can import any patient data from your file.
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Import button ─────────────────────────────────────────────────────────
    col_btn, _ = st.columns([2, 3])
    with col_btn:
        do_import = st.button(
            f"📥 Import {len(df)} Records",
            use_container_width=True,
            key="btn_do_import",
            type="primary",
        )

    if do_import:
        # Always assign to current user (admin can select different user at top)
        cg_id = uid
        with st.spinner(f"Importing {len(df)} records..."):
            imported, skipped, errors = _import_rows(df, cg_id)

        # Results banner
        if imported > 0:
            st.markdown(f"""
            <div style='background:rgba(0,229,195,0.08);border:1px solid rgba(0,229,195,0.3);
                        border-radius:14px;padding:20px 24px;margin-top:16px;'>
                <div style='font-size:1.2rem;font-weight:800;color:#00E5C3;margin-bottom:8px;'>
                    ✅ Import Complete!
                </div>
                <div style='display:flex;gap:32px;font-size:0.9rem;'>
                    <div><span style='color:#4A607A;'>Imported:</span>
                         <span style='font-weight:700;color:#34D399;font-size:1.1rem;'> {imported}</span></div>
                    <div><span style='color:#4A607A;'>Skipped (duplicates):</span>
                         <span style='font-weight:700;color:#FBBF24;font-size:1.1rem;'> {skipped}</span></div>
                    <div><span style='color:#4A607A;'>Errors:</span>
                         <span style='font-weight:700;color:#F87171;font-size:1.1rem;'> {len(errors)}</span></div>
                </div>
                <div style='margin-top:12px;font-size:0.82rem;color:#64748B;'>
                    🎉 All imported patients now appear in <b>every</b> patient dropdown automatically. 
                    Your data is isolated and managed securely.
                </div>
            </div>
            """, unsafe_allow_html=True)
            st.balloons()
        else:
            st.warning(f"⚠️ No new records imported. {skipped} duplicate(s) skipped.")

        if errors:
            with st.expander(f"⚠️ {len(errors)} row error(s)", expanded=True):
                for e in errors:
                    st.markdown(f"<span style='color:#F87171;font-size:0.83rem;'>• {e}</span>",
                                unsafe_allow_html=True)

        # ── Live preview of newly imported patients ────────────────────────
        if imported > 0:
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown(section_header("👥 Newly Imported Patients (preview)"), unsafe_allow_html=True)
            updated = get_patients(uid)
            show_cols = [c for c in
                ["patient_id","full_name","age","gender","contact",
                 "address","conditions","registered_at"]
                if c in updated.columns]
            st.dataframe(
                updated[show_cols].tail(imported).reset_index(drop=True),
                use_container_width=True,
                hide_index=True,
            )

    # ── Existing patients section ──────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    with st.expander("📋 View All Your Current Patients", expanded=False):
        my = get_patients(uid)
        if my.empty:
            st.info("No patients yet.")
        else:
            show_cols = [c for c in
                ["patient_id","full_name","age","gender","contact","conditions","registered_at"]
                if c in my.columns]
            st.dataframe(my[show_cols].reset_index(drop=True),
                         use_container_width=True, hide_index=True)