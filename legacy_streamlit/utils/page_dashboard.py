"""
utils/page_dashboard.py
Main dashboard: KPI cards, risk alerts, trend charts, anomaly summary.
"""

import streamlit as st
import pandas as pd
from utils.database import (
    get_dashboard_stats, get_patients, get_health_logs,
    get_interventions
)
from utils.ml_engine import detect_anomalies, patient_health_score
from utils.charts import (
    health_trend_bar, risk_distribution_pie, patient_comparison_chart
)
from utils.styles import metric_card, risk_badge, alert_box, section_header


def show_dashboard():
    user = st.session_state.user
    uid  = user["user_id"]

    st.markdown(f"""
    <div class='page-title'>👋 Welcome, {user['full_name']}</div>
    <div class='page-subtitle'>Home Healthcare AI Dashboard — Real-time patient monitoring</div>
    <hr class='fancy-divider'>
    """, unsafe_allow_html=True)

    # ── KPI CARDS ─────────────────────────────────────────────────────────────
    stats = get_dashboard_stats(uid)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(metric_card("🧑‍⚕️", stats["total_patients"], "Total Patients"), unsafe_allow_html=True)
    with c2:
        st.markdown(metric_card("📋", stats["total_logs"], "Health Logs"), unsafe_allow_html=True)
    with c3:
        st.markdown(metric_card("⚡", stats["total_interventions"], "Interventions"), unsafe_allow_html=True)
    with c4:
        color_val = f'<span style="color:#FF6B6B">{stats["high_risk_alerts"]}</span>' if stats["high_risk_alerts"] > 0 else stats["high_risk_alerts"]
        st.markdown(metric_card("🚨", stats["high_risk_alerts"], "High Risk Alerts"), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── ANOMALY ALERTS ────────────────────────────────────────────────────────
    logs = get_health_logs(caregiver_id=uid, limit=100)
    if not logs.empty:
        logs_with_anomaly = detect_anomalies(logs)
        anomalies = logs_with_anomaly[logs_with_anomaly["anomaly"] == True]

        if not anomalies.empty:
            st.markdown(section_header("🔴 Anomaly Alerts (AI-Detected)"), unsafe_allow_html=True)
            patients = get_patients(uid)
            pid_to_name = dict(zip(patients["patient_id"], patients["full_name"])) if not patients.empty else {}

            for _, row in anomalies.head(5).iterrows():
                pname = pid_to_name.get(row["patient_id"], row["patient_id"])
                st.markdown(alert_box(
                    f"⚠️ <b>{pname}</b> — Anomalous vitals detected at {row['timestamp']} "
                    f"| Risk: {row.get('risk_label','N/A')} | HR: {row.get('heart_rate','?')} bpm "
                    f"| SpO2: {row.get('oxygen_saturation','?')}%",
                    level="high"
                ), unsafe_allow_html=True)
        else:
            st.markdown(alert_box("✅ No anomalies detected in recent health logs.", level="low"), unsafe_allow_html=True)

    # ── CHARTS ROW ────────────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown(section_header("📊 Risk Score Trend"), unsafe_allow_html=True)
        if not logs.empty:
            st.plotly_chart(health_trend_bar(logs), use_container_width=True, key="dash_trend")
        else:
            st.info("No health logs yet. Add vitals for your patients.")

    with col_b:
        st.markdown(section_header("🎯 Risk Distribution"), unsafe_allow_html=True)
        if not logs.empty:
            st.plotly_chart(risk_distribution_pie(logs), use_container_width=True, key="dash_pie")
        else:
            st.info("No data available yet.")

    # ── PATIENT RISK COMPARISON ───────────────────────────────────────────────
    patients = get_patients(uid)
    if not patients.empty and not logs.empty:
        st.markdown(section_header("👥 Patient Risk Comparison"), unsafe_allow_html=True)
        pid_to_name = dict(zip(patients["patient_id"], patients["full_name"]))
        st.plotly_chart(patient_comparison_chart(logs, pid_to_name), use_container_width=True, key="dash_compare")

    # ── RECENT INTERVENTIONS ──────────────────────────────────────────────────
    interventions = get_interventions(caregiver_id=uid)
    if not interventions.empty:
        st.markdown(section_header("⚡ Recent Interventions"), unsafe_allow_html=True)
        display_cols = ["timestamp", "patient_id", "trigger", "status"]
        available = [c for c in display_cols if c in interventions.columns]
        st.dataframe(
            interventions[available].head(8).reset_index(drop=True),
            use_container_width=True
        )

    # ── QUICK HEALTH SCORES ───────────────────────────────────────────────────
    if not patients.empty and not logs.empty:
        st.markdown(section_header("💚 Patient Health Scores"), unsafe_allow_html=True)
        score_rows = []
        for _, pat in patients.iterrows():
            plogs = logs[logs["patient_id"] == pat["patient_id"]]
            score = patient_health_score(plogs)
            risk_count = len(plogs[plogs["risk_label"] == "High Risk"]) if "risk_label" in plogs.columns else 0
            score_rows.append({
                "Patient": pat["full_name"],
                "Age": pat["age"],
                "Health Score": f"{score}/100",
                "High Risk Logs": risk_count,
                "Last Log": plogs["timestamp"].max() if not plogs.empty else "—"
            })
        st.dataframe(pd.DataFrame(score_rows), use_container_width=True)
