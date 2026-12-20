"""
utils/page_admin.py — Super admin panel: all users, patients, logs, exports.
"""

import io
import os
import streamlit as st
import pandas as pd
from datetime import datetime

from utils.database import (
    DB_DIR, USERS_FILE, PATIENTS_FILE, HEALTH_LOGS_FILE,
    INTERVENTIONS_FILE, CARE_PLANS_FILE,
    get_all_users, get_patients, get_health_logs, get_interventions,
    get_all_care_plans, get_dashboard_stats,
)
from utils.auth_helpers import is_super_admin
from utils.styles import section_header, metric_card, page_header, info_card


def _excel_download(df: pd.DataFrame, filename: str, label: str, key: str):
    if df is None or df.empty:
        st.caption(f"No data for {label}")
        return
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    st.download_button(
        label=label,
        data=buf.getvalue(),
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=key,
        use_container_width=True,
    )


def show_admin():
    user = st.session_state.user
    if not is_super_admin(user):
        st.error("Access denied. Super administrator login required.")
        return

    st.markdown(page_header(
        "🛡️ Admin Control Panel",
        "Full system access — all registered users, patients, logs, and reports",
    ), unsafe_allow_html=True)

    stats = get_dashboard_stats(None)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown(metric_card("👥", stats.get("total_users", 0), "Registered Users"), unsafe_allow_html=True)
    with c2:
        st.markdown(metric_card("🧑‍⚕️", stats["total_patients"], "All Patients"), unsafe_allow_html=True)
    with c3:
        st.markdown(metric_card("📋", stats["total_logs"], "Health Logs"), unsafe_allow_html=True)
    with c4:
        st.markdown(metric_card("⚡", stats["total_interventions"], "Interventions"), unsafe_allow_html=True)
    with c5:
        st.markdown(metric_card("🚨", stats["high_risk_alerts"], "High Risk Alerts"), unsafe_allow_html=True)

    st.markdown(info_card(
        "🔐 Logged in as <b>System Administrator</b> — you can view and download "
        "<b>all caregiver data</b> across the platform. Other pages also show global data.",
        "teal",
    ), unsafe_allow_html=True)

    tab_users, tab_patients, tab_logs, tab_interventions, tab_plans, tab_export = st.tabs([
        "👥 All Users",
        "🧑‍⚕️ All Patients",
        "📋 Health Logs",
        "⚡ Interventions",
        "📄 Care Plans",
        "📥 Export All",
    ])

    users_df = get_all_users()
    patients_df = get_patients()
    logs_df = get_health_logs(limit=5000)
    interventions_df = get_interventions()
    plans_df = get_all_care_plans()

    with tab_users:
        st.markdown(section_header("👥 Registered Users (Sign Up / Login Records)"), unsafe_allow_html=True)
        if users_df.empty:
            st.info("No users registered yet.")
        else:
            st.dataframe(users_df, use_container_width=True, hide_index=True)
            st.caption(f"Total: {len(users_df)} user(s)")

    with tab_patients:
        st.markdown(section_header("🧑‍⚕️ All Patients (Every Caregiver)"), unsafe_allow_html=True)
        if patients_df.empty:
            st.info("No patients in the system.")
        else:
            st.dataframe(patients_df, use_container_width=True, hide_index=True)
            st.caption(f"Total: {len(patients_df)} patient(s)")

    with tab_logs:
        st.markdown(section_header("📋 All Health Logs"), unsafe_allow_html=True)
        if logs_df.empty:
            st.info("No health logs recorded.")
        else:
            st.dataframe(logs_df, use_container_width=True, hide_index=True)
            st.caption(f"Showing {len(logs_df)} log(s)")

    with tab_interventions:
        st.markdown(section_header("⚡ All AI Interventions"), unsafe_allow_html=True)
        if interventions_df.empty:
            st.info("No interventions recorded.")
        else:
            st.dataframe(interventions_df, use_container_width=True, hide_index=True)

    with tab_plans:
        st.markdown(section_header("📄 All Care Plans"), unsafe_allow_html=True)
        if plans_df.empty:
            st.info("No care plans saved.")
        else:
            st.dataframe(plans_df, use_container_width=True, hide_index=True)

    with tab_export:
        st.markdown(section_header("📥 Download Full Database (Excel)"), unsafe_allow_html=True)
        st.markdown(
            "Export complete datasets for reporting, auditing, or backup.",
            unsafe_allow_html=True,
        )
        e1, e2, e3 = st.columns(3)
        e4, e5, e6 = st.columns(3)
        ts = datetime.now().strftime("%Y%m%d_%H%M")
        with e1:
            _excel_download(users_df, f"all_users_{ts}.xlsx", "⬇️ Users Excel", "adm_x_users")
        with e2:
            _excel_download(patients_df, f"all_patients_{ts}.xlsx", "⬇️ Patients Excel", "adm_x_pat")
        with e3:
            _excel_download(logs_df, f"all_health_logs_{ts}.xlsx", "⬇️ Health Logs Excel", "adm_x_logs")
        with e4:
            _excel_download(interventions_df, f"all_interventions_{ts}.xlsx", "⬇️ Interventions Excel", "adm_x_int")
        with e5:
            _excel_download(plans_df, f"all_care_plans_{ts}.xlsx", "⬇️ Care Plans Excel", "adm_x_cp")
        with e6:
            if st.button("📂 Open Data Folder", use_container_width=True, key="adm_open_dir"):
                st.info(f"Data files location: `{os.path.abspath(DB_DIR)}`")

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(section_header("📦 Raw Database Files"), unsafe_allow_html=True)
        raw_files = [
            ("users.xlsx", USERS_FILE),
            ("patients.xlsx", PATIENTS_FILE),
            ("health_logs.xlsx", HEALTH_LOGS_FILE),
            ("interventions.xlsx", INTERVENTIONS_FILE),
            ("care_plans.xlsx", CARE_PLANS_FILE),
        ]
        for label, path in raw_files:
            if os.path.exists(path):
                with open(path, "rb") as f:
                    st.download_button(
                        f"⬇️ Download {label}",
                        data=f.read(),
                        file_name=label,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key=f"raw_{label}",
                        use_container_width=True,
                    )
