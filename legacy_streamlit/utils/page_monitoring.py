"""
utils/page_monitoring.py
Remote Monitoring: log vitals, compute risk score, trigger AI interventions.
"""

import streamlit as st
from utils.database import (
    get_patients, add_health_log, add_intervention, get_health_logs
)
from utils.ml_engine import compute_risk_score, generate_risk_triggers
from utils.groq_ai import recommend_intervention
from utils.charts import risk_gauge, vitals_line_chart, multi_vitals_radar
from utils.styles import section_header, risk_badge, alert_box


def show_monitoring():
    user = st.session_state.user
    uid  = user["user_id"]

    st.markdown("""
    <div class='page-title'>📡 Remote Health Monitoring</div>
    <div class='page-subtitle'>Log vital signs, predict risk, and trigger timely interventions</div>
    <hr class='fancy-divider'>
    """, unsafe_allow_html=True)

    patients = get_patients(uid)
    if patients.empty:
        st.warning("⚠️ No patients registered. Please add patients first.")
        return

    tab1, tab2 = st.tabs(["📥 Log Vitals", "📊 Monitoring History"])

    # ── TAB 1: LOG VITALS ─────────────────────────────────────────────────────
    with tab1:
        patient_map = {row["full_name"]: row["patient_id"] for _, row in patients.iterrows()}
        selected    = st.selectbox("👤 Select Patient", list(patient_map.keys()), key="mon_patient")
        pid         = patient_map[selected]

        st.markdown(section_header("🩺 Enter Vital Signs"), unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            heart_rate  = st.number_input("❤️ Heart Rate (bpm)", min_value=30, max_value=250, value=72, step=1)
            bp_sys      = st.number_input("🩸 Blood Pressure Systolic", min_value=60, max_value=250, value=120, step=1)
            bp_dia      = st.number_input("🩸 Blood Pressure Diastolic", min_value=40, max_value=150, value=80, step=1)
        with col2:
            temperature = st.number_input("🌡️ Temperature (°C)", min_value=34.0, max_value=42.0, value=36.6, step=0.1, format="%.1f")
            oxygen_sat  = st.number_input("🫁 Oxygen Saturation (%)", min_value=70, max_value=100, value=98, step=1)
            glucose     = st.number_input("🍬 Glucose Level (mg/dL)", min_value=40, max_value=600, value=95, step=1)
        with col3:
            weight      = st.number_input("⚖️ Weight (kg)", min_value=20.0, max_value=300.0, value=70.0, step=0.5, format="%.1f")
            pain_level  = st.slider("😣 Pain Level (0-10)", 0, 10, 0)
            notes       = st.text_area("📝 Notes", placeholder="Any observations...", height=80)

        vitals = {
            "heart_rate":           heart_rate,
            "blood_pressure_sys":   bp_sys,
            "blood_pressure_dia":   bp_dia,
            "temperature":          temperature,
            "oxygen_saturation":    oxygen_sat,
            "glucose_level":        glucose,
            "weight":               weight,
            "pain_level":           pain_level,
            "notes":                notes
        }

        # Live risk preview
        score, label = compute_risk_score(vitals)
        triggers     = generate_risk_triggers(vitals, score, label)

        st.markdown("<br>", unsafe_allow_html=True)
        col_gauge, col_triggers = st.columns([1, 1])
        with col_gauge:
            st.plotly_chart(risk_gauge(score, label), use_container_width=True, key="live_gauge")
        with col_triggers:
            st.markdown(section_header("⚠️ Risk Triggers"), unsafe_allow_html=True)
            level = "low" if label == "Low Risk" else ("moderate" if label == "Moderate Risk" else "high")
            for t in triggers:
                st.markdown(alert_box(t, level), unsafe_allow_html=True)

        # Radar preview
        st.markdown(section_header("🎯 Vitals Radar Preview"), unsafe_allow_html=True)
        st.plotly_chart(multi_vitals_radar(vitals), use_container_width=True, key="live_radar")

        st.markdown("<br>", unsafe_allow_html=True)
        col_save, col_intervene = st.columns(2)

        with col_save:
            if st.button("💾 Save Health Log", use_container_width=True, key="btn_save_log"):
                log_id = add_health_log(pid, uid, vitals, score, label)
                st.success(f"Health log saved! ID: `{log_id}` | Risk: {label} ({score})")
                if label == "High Risk":
                    st.error("🚨 HIGH RISK DETECTED! Consider triggering an intervention.")

        with col_intervene:
            if st.button("⚡ Save & Trigger Intervention", use_container_width=True, key="btn_intervene"):
                log_id = add_health_log(pid, uid, vitals, score, label)
                patient = patients[patients["patient_id"] == pid].iloc[0].to_dict()

                with st.spinner("🤖 AI generating intervention recommendation..."):
                    recommendation = recommend_intervention(patient, vitals, triggers, label)

                trigger_text = " | ".join(triggers)
                iid = add_intervention(pid, uid, trigger_text, recommendation, "Active")
                st.success(f"Log saved & Intervention created! ID: `{iid}`")

                st.markdown(section_header("🤖 AI Recommendation"), unsafe_allow_html=True)
                st.markdown(f"""
                <div style='background:#0D2A1E; border:1px solid #0D4A35; border-radius:12px; padding:16px; line-height:1.8;'>
                    {recommendation.replace(chr(10), '<br>')}
                </div>
                """, unsafe_allow_html=True)

    # ── TAB 2: MONITORING HISTORY ─────────────────────────────────────────────
    with tab2:
        patient_map2 = {row["full_name"]: row["patient_id"] for _, row in patients.iterrows()}
        sel2         = st.selectbox("👤 Select Patient", list(patient_map2.keys()), key="mon_hist_patient")
        pid2         = patient_map2[sel2]

        logs = get_health_logs(patient_id=pid2, limit=50)
        if logs.empty:
            st.info("No health logs yet for this patient.")
            return

        st.markdown(f"**Showing last {len(logs)} logs**")

        # Charts
        metrics_to_show = [
            ("heart_rate", "Heart Rate (bpm)"),
            ("oxygen_saturation", "Oxygen Saturation (%)"),
            ("blood_pressure_sys", "BP Systolic (mmHg)"),
            ("temperature", "Temperature (°C)"),
            ("glucose_level", "Glucose (mg/dL)"),
            ("risk_score", "Risk Score"),
        ]

        for i in range(0, len(metrics_to_show), 2):
            c1, c2 = st.columns(2)
            for col, (metric, label) in zip([c1, c2], metrics_to_show[i:i+2]):
                with col:
                    fig = vitals_line_chart(logs, metric, label)
                    st.plotly_chart(fig, use_container_width=True, key=f"hist_{metric}_{pid2}")

        # Raw data table
        st.markdown(section_header("📋 Raw Log Data"), unsafe_allow_html=True)
        display_cols = [
            "timestamp", "heart_rate", "blood_pressure_sys", "blood_pressure_dia",
            "temperature", "oxygen_saturation", "glucose_level",
            "risk_score", "risk_label"
        ]
        available = [c for c in display_cols if c in logs.columns]
        st.dataframe(logs[available].reset_index(drop=True), use_container_width=True)
