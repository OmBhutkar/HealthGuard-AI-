"""
utils/page_care_plans.py
Personalized AI Care Plans: generate, view, and manage care plans per patient.
"""

import streamlit as st
from utils.database import (
    get_patients, get_patient_by_id, get_health_logs,
    get_care_plan, save_care_plan
)
from utils.ml_engine import compute_risk_score
from utils.groq_ai import generate_care_plan, generate_medication_schedule, generate_health_summary
from utils.ml_engine import get_vitals_summary, trend_analysis
from utils.styles import section_header, care_plan_section, risk_badge


def show_care_plans():
    user = st.session_state.user
    uid  = user["user_id"]

    st.markdown("""
    <div class='page-title'>📋 Personalized Care Plans</div>
    <div class='page-subtitle'>AI-generated individualized treatment strategies for each patient</div>
    <hr class='fancy-divider'>
    """, unsafe_allow_html=True)

    patients = get_patients(uid)
    if patients.empty:
        st.warning("No patients registered yet.")
        return

    patient_map  = {row["full_name"]: row["patient_id"] for _, row in patients.iterrows()}
    selected     = st.selectbox("👤 Select Patient", list(patient_map.keys()))
    pid          = patient_map[selected]
    patient      = get_patient_by_id(pid)

    if not patient:
        st.error("Patient not found.")
        return

    # Patient mini-card
    st.markdown(f"""
    <div style='background:#1A2535; border:1px solid #1E3A5F; border-radius:12px; padding:14px; margin-bottom:16px;'>
        <b style='color:#00C9A7;'>{patient['full_name']}</b>
        <span style='color:#7AA8CC; font-size:0.85rem;'>
        &nbsp;|&nbsp; Age: {patient['age']} &nbsp;|&nbsp; {patient['gender']} &nbsp;|&nbsp;
        Conditions: {patient.get('conditions','None')}
        </span>
    </div>
    """, unsafe_allow_html=True)

    logs = get_health_logs(patient_id=pid, limit=30)

    tab1, tab2, tab3 = st.tabs(["🤖 Generate Plan", "📄 Current Plan", "💊 Medication Schedule"])

    # ── TAB 1: GENERATE ───────────────────────────────────────────────────────
    with tab1:
        st.markdown(section_header("🩺 Enter Latest Vitals for Plan Generation"), unsafe_allow_html=True)

        # Pre-fill with last log if available
        last_vitals = {}
        if not logs.empty:
            last_vitals = logs.iloc[0].to_dict()
            st.info(f"ℹ️ Pre-filled with latest vitals from {last_vitals.get('timestamp', 'N/A')}")

        col1, col2, col3 = st.columns(3)
        with col1:
            hr  = st.number_input("Heart Rate (bpm)", value=int(last_vitals.get("heart_rate", 72)))
            bps = st.number_input("BP Systolic", value=int(last_vitals.get("blood_pressure_sys", 120)))
            bpd = st.number_input("BP Diastolic", value=int(last_vitals.get("blood_pressure_dia", 80)))
        with col2:
            temp = st.number_input("Temperature (°C)", value=float(last_vitals.get("temperature", 36.6)), format="%.1f")
            spo2 = st.number_input("Oxygen Saturation (%)", value=int(last_vitals.get("oxygen_saturation", 98)))
            gluc = st.number_input("Glucose (mg/dL)", value=int(last_vitals.get("glucose_level", 95)))
        with col3:
            pain = st.slider("Pain Level (0-10)", 0, 10, int(last_vitals.get("pain_level", 0)))
            wt   = st.number_input("Weight (kg)", value=float(last_vitals.get("weight", 70.0)), format="%.1f")

        vitals = {
            "heart_rate": hr, "blood_pressure_sys": bps, "blood_pressure_dia": bpd,
            "temperature": temp, "oxygen_saturation": spo2, "glucose_level": gluc,
            "pain_level": pain, "weight": wt
        }
        score, label = compute_risk_score(vitals)

        st.markdown(f"""
        <div style='margin: 12px 0; padding: 10px 16px; background:#1A2535; border-radius:8px;'>
            Computed Risk: {risk_badge(label)} &nbsp; Score: 
            <b style='color:#FFC75F;'>{score}/100</b>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🤖 Generate AI Care Plan", use_container_width=True, key="btn_gen_plan"):
            with st.spinner("🧠 AI is crafting a personalized care plan..."):
                plan = generate_care_plan(patient, vitals, label)

            save_care_plan(pid, uid, plan)
            st.success("✅ Care plan generated and saved!")

            # Display
            st.markdown(section_header("📋 Generated Care Plan"), unsafe_allow_html=True)
            fields = [
                ("🔬", "Diagnosis",   "diagnosis"),
                ("🎯", "Goals",       "goals"),
                ("💊", "Medications", "medications"),
                ("🥗", "Diet",        "diet"),
                ("🏃", "Exercise",    "exercise"),
                ("📡", "Monitoring",  "monitoring"),
                ("📅", "Follow Up",   "follow_up"),
                ("🤖", "AI Notes",    "ai_notes"),
            ]
            c1, c2 = st.columns(2)
            for i, (icon, title, key) in enumerate(fields):
                with (c1 if i % 2 == 0 else c2):
                    st.markdown(care_plan_section(icon, title, plan.get(key, "N/A")), unsafe_allow_html=True)

    # ── TAB 2: CURRENT PLAN ───────────────────────────────────────────────────
    with tab2:
        plan = get_care_plan(pid)
        if not plan:
            st.info("No care plan generated yet. Use 'Generate Plan' tab.")
        else:
            st.markdown(f"*Created: {plan.get('created_at','N/A')}*")
            fields = [
                ("🔬","Diagnosis","diagnosis"), ("🎯","Goals","goals"),
                ("💊","Medications","medications"), ("🥗","Diet","diet"),
                ("🏃","Exercise","exercise"), ("📡","Monitoring","monitoring"),
                ("📅","Follow Up","follow_up"), ("🤖","AI Notes","ai_notes"),
            ]
            c1, c2 = st.columns(2)
            for i, (icon, title, key) in enumerate(fields):
                with (c1 if i % 2 == 0 else c2):
                    st.markdown(care_plan_section(icon, title, plan.get(key, "N/A")), unsafe_allow_html=True)

            # AI Health Summary
            st.markdown("<br>", unsafe_allow_html=True)
            if not logs.empty and st.button("📝 Generate AI Health Summary Report", key="btn_summary"):
                summary_stats = get_vitals_summary(logs)
                trends = {m: trend_analysis(logs, m) for m in
                          ["heart_rate", "oxygen_saturation", "glucose_level", "blood_pressure_sys"]}
                with st.spinner("Writing health summary..."):
                    summary = generate_health_summary(patient, summary_stats, trends)
                st.markdown(f"""
                <div style='background:#0D2230; border:1px solid #1E3A5F; border-radius:12px; padding:20px; line-height:1.9;'>
                    {summary.replace(chr(10), '<br>')}
                </div>
                """, unsafe_allow_html=True)

    # ── TAB 3: MEDICATION SCHEDULE ────────────────────────────────────────────
    with tab3:
        st.markdown(section_header("💊 AI Medication Schedule"), unsafe_allow_html=True)
        st.markdown(f"""
        <div style='background:#1A2535; border-radius:8px; padding:12px; margin-bottom:12px; font-size:0.88rem; color:#A0C4E8;'>
            Current Medications: <b style='color:#FFC75F;'>{patient.get('medications','None listed')}</b>
        </div>
        """, unsafe_allow_html=True)

        if st.button("🤖 Generate Medication Schedule", use_container_width=True, key="btn_med_sched"):
            with st.spinner("Generating schedule..."):
                schedule = generate_medication_schedule(patient)
            st.markdown(f"""
            <div style='background:#0D2A1E; border:1px solid #0D4A35; border-radius:12px; padding:20px;
                        line-height:2; font-family:"Space Mono", monospace; font-size:0.85rem; color:#C8DFF0;'>
                {schedule.replace(chr(10), '<br>')}
            </div>
            """, unsafe_allow_html=True)
