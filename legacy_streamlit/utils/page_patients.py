"""
utils/page_patients.py
Patient Management: register new patients, view list, detailed profile.
"""

import streamlit as st
import pandas as pd
from utils.database import (
    add_patient, get_patients, get_patient_by_id,
    get_health_logs, get_care_plan
)
from utils.ml_engine import patient_health_score, get_vitals_summary, trend_analysis
from utils.charts import vitals_line_chart, multi_vitals_radar
from utils.styles import section_header, metric_card, risk_badge, care_plan_section


def show_patients():
    user = st.session_state.user
    uid  = user["user_id"]

    st.markdown("""
    <div class='page-title'>🧑‍⚕️ Patient Management</div>
    <div class='page-subtitle'>Register patients, view profiles and health history</div>
    <hr class='fancy-divider'>
    """, unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(["📋 Patient List", "➕ Add Patient", "🔍 Patient Profile"])

    # ── TAB 1: PATIENT LIST ───────────────────────────────────────────────────
    with tab1:
        patients = get_patients(uid)
        if patients.empty:
            st.info("No patients registered yet. Use the 'Add Patient' tab to register one.")
        else:
            st.markdown(f"**{len(patients)} patients registered**")
            logs = get_health_logs(caregiver_id=uid, limit=500)

            display_rows = []
            for _, p in patients.iterrows():
                plogs = logs[logs["patient_id"] == p["patient_id"]] if not logs.empty else pd.DataFrame()
                score = patient_health_score(plogs)
                last_risk = plogs["risk_label"].iloc[0] if not plogs.empty and "risk_label" in plogs.columns else "No Data"
                display_rows.append({
                    "ID":           p["patient_id"],
                    "Name":         p["full_name"],
                    "Age":          p["age"],
                    "Gender":       p["gender"],
                    "Conditions":   p["conditions"],
                    "Health Score": score,
                    "Last Risk":    last_risk,
                    "Registered":   str(p["registered_at"])[:10]
                })
            st.dataframe(pd.DataFrame(display_rows), use_container_width=True)

    # ── TAB 2: ADD PATIENT ────────────────────────────────────────────────────
    with tab2:
        st.markdown(section_header("📝 Register New Patient"), unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            full_name   = st.text_input("Full Name *", placeholder="John Doe")
            age         = st.number_input("Age *", min_value=1, max_value=120, value=60)
            gender      = st.selectbox("Gender *", ["Male", "Female", "Other"])
            contact     = st.text_input("Contact Number", placeholder="+91 98765 43210")
        with col2:
            address         = st.text_area("Home Address", placeholder="123 Main St, City", height=80)
            conditions      = st.text_area("Existing Conditions", placeholder="e.g. Diabetes Type 2, Hypertension", height=80)
            medications     = st.text_area("Current Medications", placeholder="e.g. Metformin 500mg, Amlodipine 5mg", height=80)
            emergency_contact = st.text_input("Emergency Contact", placeholder="Name & Phone")

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("✅ Register Patient", use_container_width=True):
            if not full_name or not age:
                st.error("Full Name and Age are required.")
            else:
                pid = add_patient(
                    uid, full_name, age, gender, contact,
                    address, conditions, medications, emergency_contact
                )
                st.success(f"Patient **{full_name}** registered successfully! Patient ID: `{pid}`")
                st.balloons()

    # ── TAB 3: PATIENT PROFILE ────────────────────────────────────────────────
    with tab3:
        patients = get_patients(uid)
        if patients.empty:
            st.info("No patients found. Please add patients first.")
            return

        patient_options = {row["full_name"]: row["patient_id"] for _, row in patients.iterrows()}
        selected_name   = st.selectbox("Select Patient", list(patient_options.keys()))
        pid             = patient_options[selected_name]
        patient         = get_patient_by_id(pid)

        if not patient:
            st.error("Patient not found.")
            return

        # Profile Header
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            st.markdown(f"""
            <div style='background:#1A2535; border:1px solid #1E3A5F; border-radius:16px; padding:20px;'>
                <div style='font-size:1.4rem; font-weight:800; color:#00C9A7;'>
                    {'👨' if patient['gender']=='Male' else '👩'} {patient['full_name']}
                </div>
                <div style='color:#7AA8CC; font-size:0.9rem; margin-top:6px;'>
                    🎂 Age: {patient['age']} &nbsp;|&nbsp; 
                    🧬 Gender: {patient['gender']} &nbsp;|&nbsp; 
                    📞 {patient.get('contact','N/A')}
                </div>
                <div style='color:#A0C4E8; font-size:0.85rem; margin-top:8px;'>
                    🏠 {patient.get('address','N/A')}
                </div>
                <div style='margin-top:12px; color:#C8DFF0; font-size:0.85rem;'>
                    <b style="color:#FFC75F;">Conditions:</b> {patient.get('conditions','None')}<br>
                    <b style="color:#FFC75F;">Medications:</b> {patient.get('medications','None')}<br>
                    <b style="color:#FF6B6B;">Emergency:</b> {patient.get('emergency_contact','N/A')}
                </div>
            </div>
            """, unsafe_allow_html=True)

        logs = get_health_logs(patient_id=pid)
        with col2:
            score = patient_health_score(logs)
            color = "#00C9A7" if score >= 70 else ("#FFC75F" if score >= 40 else "#FF6B6B")
            st.markdown(f"""
            <div class='metric-card'>
                <div class='icon'>💚</div>
                <div class='value' style='color:{color};'>{score}</div>
                <div class='label'>Health Score</div>
            </div>""", unsafe_allow_html=True)
        with col3:
            total = len(logs)
            st.markdown(metric_card("📋", total, "Total Logs"), unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Vitals Charts
        if not logs.empty:
            st.markdown(section_header("📈 Vital Sign Trends"), unsafe_allow_html=True)
            metrics = [
                ("heart_rate", "Heart Rate (bpm)"),
                ("oxygen_saturation", "Oxygen Saturation (%)"),
                ("blood_pressure_sys", "Blood Pressure Systolic"),
                ("glucose_level", "Glucose Level (mg/dL)"),
            ]
            for i in range(0, len(metrics), 2):
                c1, c2 = st.columns(2)
                for col, (metric, label) in zip([c1, c2], metrics[i:i+2]):
                    with col:
                        fig = vitals_line_chart(logs, metric, label)
                        st.plotly_chart(fig, use_container_width=True, key=f"profile_{metric}_{pid}")

            # Radar of latest vitals
            latest = logs.iloc[0].to_dict()
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(section_header("🎯 Latest Vitals Radar"), unsafe_allow_html=True)
                st.plotly_chart(multi_vitals_radar(latest), use_container_width=True, key=f"radar_{pid}")
            with c2:
                st.markdown(section_header("📊 Vitals Summary"), unsafe_allow_html=True)
                summary = get_vitals_summary(logs)
                rows = []
                for metric, stats in summary.items():
                    rows.append({"Metric": metric.replace("_"," ").title(),
                                 "Mean": stats["mean"], "Std": stats["std"],
                                 "Min": stats["min"], "Max": stats["max"]})
                if rows:
                    st.dataframe(pd.DataFrame(rows), use_container_width=True)

            # Trend analysis
            st.markdown(section_header("📉 Trend Analysis"), unsafe_allow_html=True)
            trend_cols = st.columns(4)
            for i, (metric, label) in enumerate([
                ("heart_rate","Heart Rate"), ("oxygen_saturation","SpO2"),
                ("glucose_level","Glucose"), ("blood_pressure_sys","BP Sys")
            ]):
                t = trend_analysis(logs, metric)
                icon = "📈" if t["direction"]=="increasing" else ("📉" if t["direction"]=="decreasing" else "➡️")
                with trend_cols[i]:
                    st.markdown(f"""
                    <div class='metric-card'>
                        <div class='icon'>{icon}</div>
                        <div class='value' style='font-size:1rem;'>{t['direction'].title()}</div>
                        <div class='label'>{label} ({t['pct_change']:+.1f}%)</div>
                    </div>""", unsafe_allow_html=True)
        else:
            st.info("No health logs yet for this patient. Log vitals in the Remote Monitoring section.")

        # Care Plan if exists
        care_plan = get_care_plan(pid)
        if care_plan:
            st.markdown(section_header("📋 Current Care Plan"), unsafe_allow_html=True)
            fields = [
                ("🔬","Diagnosis","diagnosis"), ("🎯","Goals","goals"),
                ("💊","Medications","medications"), ("🥗","Diet","diet"),
                ("🏃","Exercise","exercise"), ("📡","Monitoring","monitoring"),
                ("📅","Follow Up","follow_up"), ("🤖","AI Notes","ai_notes")
            ]
            cols = st.columns(2)
            for i, (icon, title, key) in enumerate(fields):
                with cols[i % 2]:
                    st.markdown(care_plan_section(icon, title, care_plan.get(key, "N/A")), unsafe_allow_html=True)
