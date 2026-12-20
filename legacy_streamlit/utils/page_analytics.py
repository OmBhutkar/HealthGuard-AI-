"""
utils/page_analytics.py
Predictive Analytics: ML insights, anomaly detection results, caregiver reports.
"""

import streamlit as st
import pandas as pd
from utils.database import (
    get_patients, get_health_logs, get_interventions,
    get_all_users, HEALTH_LOGS_FILE, PATIENTS_FILE
)
from utils.ml_engine import detect_anomalies, trend_analysis, get_vitals_summary
from utils.charts import (
    vitals_line_chart, risk_distribution_pie,
    health_trend_bar, patient_comparison_chart
)
from utils.styles import section_header, alert_box, metric_card


def show_analytics():
    user = st.session_state.user
    uid  = user["user_id"]

    st.markdown("""
    <div class='page-title'>📊 Predictive Analytics</div>
    <div class='page-subtitle'>AI/ML-powered health insights, anomaly detection & trend forecasting</div>
    <hr class='fancy-divider'>
    """, unsafe_allow_html=True)

    patients = get_patients(uid)
    all_logs = get_health_logs(caregiver_id=uid, limit=500)

    if all_logs.empty:
        st.info("No health data available yet. Start logging vitals for your patients.")
        return

    tab1, tab2, tab3, tab4 = st.tabs([
        "🔍 Anomaly Detection", "📈 Trend Analysis",
        "⚡ Interventions", "📥 Export Data"
    ])

    # ── TAB 1: ANOMALY DETECTION ──────────────────────────────────────────────
    with tab1:
        st.markdown(section_header("🧠 Isolation Forest — Anomaly Detection"), unsafe_allow_html=True)
        st.markdown("""
        <div style='background:#1A2535; border-radius:8px; padding:12px; margin-bottom:16px; font-size:0.85rem; color:#7AA8CC;'>
            Using <b style='color:#00C9A7;'>Isolation Forest</b> (unsupervised ML) to detect abnormal vital sign
            patterns across all health logs. Anomalies indicate unusual combinations of vitals that deviate
            from the patient's baseline.
        </div>
        """, unsafe_allow_html=True)

        logs_with_anomaly = detect_anomalies(all_logs)
        anomalies         = logs_with_anomaly[logs_with_anomaly["anomaly"] == True]
        normal_count      = len(logs_with_anomaly) - len(anomalies)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown(metric_card("📋", len(logs_with_anomaly), "Total Logs Analyzed"), unsafe_allow_html=True)
        with col2:
            st.markdown(metric_card("🚨", len(anomalies), "Anomalies Detected"), unsafe_allow_html=True)
        with col3:
            rate = round((len(anomalies)/max(len(logs_with_anomaly),1))*100, 1)
            st.markdown(metric_card("📉", f"{rate}%", "Anomaly Rate"), unsafe_allow_html=True)

        if not anomalies.empty:
            pid_to_name = {}
            if not patients.empty:
                pid_to_name = dict(zip(patients["patient_id"], patients["full_name"]))

            st.markdown(section_header("🔴 Detected Anomalies"), unsafe_allow_html=True)
            show_cols = ["timestamp", "patient_id", "heart_rate", "blood_pressure_sys",
                         "oxygen_saturation", "temperature", "glucose_level", "risk_label"]
            available = [c for c in show_cols if c in anomalies.columns]
            anom_display = anomalies[available].copy()
            if "patient_id" in anom_display.columns:
                anom_display["Patient"] = anom_display["patient_id"].map(pid_to_name).fillna(anom_display["patient_id"])
            st.dataframe(anom_display.head(20).reset_index(drop=True), use_container_width=True)
        else:
            st.markdown(alert_box("✅ No anomalies detected — all readings are within expected patterns.", "low"), unsafe_allow_html=True)

    # ── TAB 2: TREND ANALYSIS ─────────────────────────────────────────────────
    with tab2:
        st.markdown(section_header("📈 Linear Regression Trend Analysis"), unsafe_allow_html=True)
        st.markdown("""
        <div style='background:#1A2535; border-radius:8px; padding:12px; margin-bottom:16px; font-size:0.85rem; color:#7AA8CC;'>
            <b style='color:#00C9A7;'>Linear Regression</b> applied to time-series vital data to identify
            improving, worsening, or stable health trends per patient.
        </div>
        """, unsafe_allow_html=True)

        if not patients.empty:
            patient_map = {row["full_name"]: row["patient_id"] for _, row in patients.iterrows()}
            sel_patient = st.selectbox("Select Patient", list(patient_map.keys()), key="analytics_patient")
            pid         = patient_map[sel_patient]
            plogs       = get_health_logs(patient_id=pid, limit=100)

            if not plogs.empty:
                metrics = [
                    ("heart_rate", "Heart Rate"),
                    ("oxygen_saturation", "SpO2"),
                    ("glucose_level", "Glucose"),
                    ("blood_pressure_sys", "BP Systolic"),
                    ("temperature", "Temperature"),
                    ("risk_score", "Risk Score"),
                ]

                trend_rows = []
                for metric, label in metrics:
                    t = trend_analysis(plogs, metric)
                    icon = "📈" if t["direction"] == "increasing" else ("📉" if t["direction"] == "decreasing" else "➡️")
                    trend_rows.append({
                        "Metric": label,
                        "Direction": f"{icon} {t['direction'].title()}",
                        "Slope": t["slope"],
                        "% Change": f"{t['pct_change']:+.2f}%"
                    })

                st.dataframe(pd.DataFrame(trend_rows), use_container_width=True)

                # Charts for each metric
                st.markdown(section_header("📊 Metric Charts"), unsafe_allow_html=True)
                for i in range(0, len(metrics), 2):
                    c1, c2 = st.columns(2)
                    for col, (metric, label) in zip([c1, c2], metrics[i:i+2]):
                        with col:
                            fig = vitals_line_chart(plogs, metric, label)
                            st.plotly_chart(fig, use_container_width=True, key=f"analytics_{metric}_{pid}")

                # Vitals stats
                st.markdown(section_header("📋 Statistical Summary"), unsafe_allow_html=True)
                summary = get_vitals_summary(plogs)
                rows = [{"Metric": k.replace("_"," ").title(), **v} for k, v in summary.items()]
                if rows:
                    st.dataframe(pd.DataFrame(rows), use_container_width=True)

                # Risk distribution
                col1, col2 = st.columns(2)
                with col1:
                    st.plotly_chart(risk_distribution_pie(plogs), use_container_width=True, key=f"analytics_pie_{pid}")
                with col2:
                    st.plotly_chart(health_trend_bar(plogs), use_container_width=True, key=f"analytics_bar_{pid}")
            else:
                st.info("No logs yet for this patient.")

        # Overall comparison
        if not patients.empty and not all_logs.empty:
            st.markdown(section_header("👥 All Patients Risk Comparison"), unsafe_allow_html=True)
            pid_to_name = dict(zip(patients["patient_id"], patients["full_name"]))
            st.plotly_chart(patient_comparison_chart(all_logs, pid_to_name), use_container_width=True, key="analytics_compare")

    # ── TAB 3: INTERVENTIONS ──────────────────────────────────────────────────
    with tab3:
        st.markdown(section_header("⚡ Intervention History"), unsafe_allow_html=True)
        interventions = get_interventions(caregiver_id=uid)

        if interventions.empty:
            st.info("No interventions recorded yet.")
        else:
            total = len(interventions)
            pending = len(interventions[interventions["status"] == "Pending"]) if "status" in interventions.columns else 0
            active  = len(interventions[interventions["status"] == "Active"]) if "status" in interventions.columns else 0

            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown(metric_card("⚡", total, "Total Interventions"), unsafe_allow_html=True)
            with col2:
                st.markdown(metric_card("🟡", pending, "Pending"), unsafe_allow_html=True)
            with col3:
                st.markdown(metric_card("🟢", active, "Active"), unsafe_allow_html=True)

            st.markdown("<br>", unsafe_allow_html=True)

            for _, row in interventions.head(15).iterrows():
                pname = "Unknown"
                if not patients.empty:
                    match = patients[patients["patient_id"] == row.get("patient_id")]
                    if not match.empty:
                        pname = match.iloc[0]["full_name"]

                status = row.get("status", "N/A")
                badge_color = "#00C9A7" if status == "Active" else "#FFC75F"
                st.markdown(f"""
                <div style='background:#1A2535; border:1px solid #1E3A5F; border-radius:12px; padding:14px; margin-bottom:10px;'>
                    <div style='display:flex; justify-content:space-between; align-items:center;'>
                        <span style='font-weight:700; color:#E8F4FD;'>⚡ {pname}</span>
                        <span style='font-size:0.78rem; color:{badge_color}; border:1px solid {badge_color}; padding:2px 10px; border-radius:20px;'>{status}</span>
                    </div>
                    <div style='font-size:0.8rem; color:#7AA8CC; margin:4px 0;'>📅 {row.get('timestamp','N/A')}</div>
                    <div style='font-size:0.85rem; color:#FFC75F; margin:4px 0;'>🚨 {row.get('trigger','N/A')}</div>
                    <div style='font-size:0.85rem; color:#C8DFF0; margin-top:6px; line-height:1.6;'>
                        {str(row.get('recommendation','N/A'))[:300]}
                    </div>
                </div>
                """, unsafe_allow_html=True)

    # ── TAB 4: EXPORT ─────────────────────────────────────────────────────────
    with tab4:
        st.markdown(section_header("📥 Export Data"), unsafe_allow_html=True)
        st.markdown("""
        <div style='color:#7AA8CC; font-size:0.9rem; margin-bottom:16px;'>
            Download all your data as Excel files for offline analysis or reporting.
        </div>
        """, unsafe_allow_html=True)

        import os, shutil

        files = [
            ("📋 Health Logs", HEALTH_LOGS_FILE, "health_logs.xlsx"),
            ("🧑‍⚕️ Patients", PATIENTS_FILE, "patients.xlsx"),
        ]

        for label, path, fname in files:
            if os.path.exists(path):
                with open(path, "rb") as f:
                    st.download_button(
                        label=f"⬇️ Download {label}",
                        data=f,
                        file_name=fname,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key=f"dl_{fname}"
                    )
            else:
                st.info(f"{label} — No data yet.")
