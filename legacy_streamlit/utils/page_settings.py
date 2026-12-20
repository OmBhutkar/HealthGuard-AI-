"""
utils/page_settings.py
User Settings: profile info, system info, all-users admin view.
"""

import streamlit as st
import pandas as pd
from utils.database import get_all_users, get_patients, get_health_logs
from utils.styles import section_header, metric_card


def show_settings():
    user = st.session_state.user
    uid  = user["user_id"]

    st.markdown("""
    <div class='page-title'>⚙️ Settings & Profile</div>
    <div class='page-subtitle'>Manage your account and view system information</div>
    <hr class='fancy-divider'>
    """, unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(["👤 My Profile", "📊 My Statistics", "🔧 System Info"])

    # ── TAB 1: PROFILE ────────────────────────────────────────────────────────
    with tab1:
        st.markdown(f"""
        <div style='background: linear-gradient(135deg, #1A2535, #141F30);
                    border: 1px solid #1E3A5F; border-radius: 20px; padding: 30px; max-width: 500px;'>
            <div style='font-size: 3.5rem; text-align: center; margin-bottom: 12px;'>
                {'👨‍⚕️' if user.get('role') in ['Doctor','Nurse'] else '🧑‍💻'}
            </div>
            <div style='text-align: center;'>
                <div style='font-size: 1.4rem; font-weight: 800; color: #00C9A7;'>{user.get('full_name','N/A')}</div>
                <div style='color: #7AA8CC; margin: 4px 0;'>@{user.get('username','N/A')}</div>
                <div style='background: #0D3A2A; color: #00C9A7; border: 1px solid #00C9A7;
                            display: inline-block; padding: 3px 14px; border-radius: 20px;
                            font-size: 0.8rem; font-weight: 700; margin: 8px 0;'>
                    {user.get('role','Caregiver')}
                </div>
            </div>
            <hr style='border-color: #1E3A5F; margin: 16px 0;'>
            <div style='font-size: 0.88rem; color: #A0C4E8; line-height: 2;'>
                <div>📧 <b>Email:</b> {user.get('email','N/A')}</div>
                <div>🆔 <b>User ID:</b> {user.get('user_id','N/A')}</div>
                <div>📅 <b>Member Since:</b> {str(user.get('created_at','N/A'))[:10]}</div>
                <div>🕐 <b>Last Login:</b> {str(user.get('last_login','N/A'))[:19]}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ── TAB 2: STATISTICS ─────────────────────────────────────────────────────
    with tab2:
        st.markdown(section_header("📊 Your Activity Statistics"), unsafe_allow_html=True)

        patients   = get_patients(uid)
        all_logs   = get_health_logs(caregiver_id=uid, limit=1000)

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.markdown(metric_card("🧑‍⚕️", len(patients), "Patients"), unsafe_allow_html=True)
        with col2:
            st.markdown(metric_card("📋", len(all_logs), "Health Logs"), unsafe_allow_html=True)
        with col3:
            hr_count = len(all_logs[all_logs["risk_label"]=="High Risk"]) if not all_logs.empty and "risk_label" in all_logs.columns else 0
            st.markdown(metric_card("🚨", hr_count, "High Risk Logs"), unsafe_allow_html=True)
        with col4:
            avg_risk = round(all_logs["risk_score"].mean(), 1) if not all_logs.empty and "risk_score" in all_logs.columns else "N/A"
            st.markdown(metric_card("📉", avg_risk, "Avg Risk Score"), unsafe_allow_html=True)

        if not all_logs.empty and "risk_label" in all_logs.columns:
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown(section_header("Risk Label Breakdown"), unsafe_allow_html=True)
            breakdown = all_logs["risk_label"].value_counts().reset_index()
            breakdown.columns = ["Risk Level", "Count"]
            breakdown["Percentage"] = (breakdown["Count"] / breakdown["Count"].sum() * 100).round(1)
            st.dataframe(breakdown, use_container_width=True)

    # ── TAB 3: SYSTEM INFO ────────────────────────────────────────────────────
    with tab3:
        st.markdown(section_header("🔧 System Information"), unsafe_allow_html=True)

        st.markdown("""
        <div style='background:#1A2535; border:1px solid #1E3A5F; border-radius:12px; padding:20px; line-height:2.2; font-size:0.9rem;'>
            <div>🏥 <b style='color:#00C9A7;'>Platform:</b> HealthGuard AI — Home Healthcare Management</div>
            <div>🤖 <b style='color:#00C9A7;'>AI Engine:</b> Groq LLM (Llama 3 8B)</div>
            <div>🧠 <b style='color:#00C9A7;'>ML Models:</b> Isolation Forest (Anomaly), Linear Regression (Trends), Rule-based Risk Scoring</div>
            <div>💾 <b style='color:#00C9A7;'>Database:</b> Excel (.xlsx) — auto-created on first run</div>
            <div>📊 <b style='color:#00C9A7;'>Charts:</b> Plotly (interactive)</div>
            <div>🎨 <b style='color:#00C9A7;'>UI:</b> Streamlit + Custom CSS</div>
            <div>🔐 <b style='color:#00C9A7;'>Auth:</b> bcrypt password hashing</div>
            <div>📦 <b style='color:#00C9A7;'>Version:</b> 1.0.0</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(section_header("👥 Registered Users (Admin View)"), unsafe_allow_html=True)
        if user.get("role") in ["Admin", "Doctor"]:
            users_df = get_all_users()
            if not users_df.empty:
                st.dataframe(users_df[["user_id","username","full_name","role","email","created_at","last_login"]], use_container_width=True)
        else:
            st.info("Admin/Doctor role required to view all users.")

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(section_header("🔑 AI Capabilities"), unsafe_allow_html=True)
        capabilities = [
            ("🔮", "Predictive Risk Analysis", "Weighted rule-based scoring + ML (0–100 scale)"),
            ("🔍", "Anomaly Detection", "Isolation Forest on multi-variate vital signs"),
            ("📈", "Trend Forecasting", "Linear Regression on time-series health data"),
            ("📋", "Care Plan Generation", "Groq LLM generating personalized treatment plans"),
            ("⚡", "Intervention Recommendation", "AI-triggered when risk thresholds are exceeded"),
            ("💊", "Medication Scheduling", "AI-generated daily medication schedules"),
            ("📝", "Health Summary Reports", "Narrative health summaries from statistical data"),
            ("🤖", "AI Health Chatbot", "Multi-turn conversation with patient context awareness"),
        ]
        for icon, title, desc in capabilities:
            st.markdown(f"""
            <div style='background:#1A2535; border-left:3px solid #00C9A7; border-radius:0 8px 8px 0;
                        padding:10px 14px; margin-bottom:8px;'>
                <b style='color:#00C9A7;'>{icon} {title}</b>
                <span style='color:#7AA8CC; font-size:0.85rem;'> — {desc}</span>
            </div>
            """, unsafe_allow_html=True)
