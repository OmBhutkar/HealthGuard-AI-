"""
app.py — HealthGuard AI: Home Healthcare Management Platform
Run with: streamlit run app.py
"""

import streamlit as st

# ── PAGE CONFIG ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="HealthGuard AI",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── IMPORTS ───────────────────────────────────────────────────────────────────
from utils.styles import inject_css
from utils.auth_page import show_auth
from utils.page_dashboard import show_dashboard
from utils.page_patients import show_patients
from utils.page_monitoring import show_monitoring
from utils.page_care_plans import show_care_plans
from utils.page_assistant import show_assistant
from utils.page_analytics import show_analytics
from utils.page_settings import show_settings

# ── INIT SESSION STATE ────────────────────────────────────────────────────────
if "user" not in st.session_state:
    st.session_state.user = None
if "page" not in st.session_state:
    st.session_state.page = "Dashboard"

inject_css()

# ── AUTH GATE ─────────────────────────────────────────────────────────────────
if st.session_state.user is None:
    show_auth()
    st.stop()

# ── SIDEBAR NAVIGATION ────────────────────────────────────────────────────────
user = st.session_state.user

with st.sidebar:
    # Logo & user info
    st.markdown(f"""
    <div style='text-align:center; padding: 16px 0 8px 0;'>
        <div style='font-size:2.5rem;'>🏥</div>
        <div style='font-size:1.1rem; font-weight:800; color:#00C9A7; margin:4px 0;'>HealthGuard AI</div>
        <div style='font-size:0.75rem; color:#4A7A9B;'>Home Healthcare Platform</div>
    </div>
    <hr style='border-color:#1E3A5F; margin:10px 0;'>
    <div style='background:#1A2535; border:1px solid #1E3A5F; border-radius:10px;
                padding:10px 12px; margin-bottom:16px;'>
        <div style='font-size:0.8rem; color:#7AA8CC;'>Logged in as</div>
        <div style='font-weight:700; color:#E8F4FD; font-size:0.95rem;'>{user.get('full_name','')}</div>
        <div style='font-size:0.75rem; color:#00C9A7;'>{user.get('role','Caregiver')} · {user.get('user_id','')}</div>
    </div>
    """, unsafe_allow_html=True)

    # Navigation menu
    NAV_ITEMS = {
        "🏠 Dashboard":         "Dashboard",
        "🧑‍⚕️ Patients":       "Patients",
        "📡 Remote Monitoring": "Monitoring",
        "📋 Care Plans":        "Care Plans",
        "📊 Analytics":         "Analytics",
        "🤖 AI Assistant":      "Assistant",
        "⚙️ Settings":          "Settings",
    }

    st.markdown("<div style='font-size:0.72rem; color:#4A7A9B; letter-spacing:1.5px; text-transform:uppercase; margin-bottom:6px;'>Navigation</div>", unsafe_allow_html=True)

    for label, page_key in NAV_ITEMS.items():
        is_active = st.session_state.page == page_key
        btn_style = """
            background: linear-gradient(90deg, #0D3A2A, #0A2D21);
            border-left: 3px solid #00C9A7;
            color: #00C9A7;
        """ if is_active else ""

        if st.button(label, key=f"nav_{page_key}", use_container_width=True):
            st.session_state.page = page_key
            st.rerun()

    st.markdown("<hr style='border-color:#1E3A5F; margin:16px 0;'>", unsafe_allow_html=True)

    # Logout
    if st.button("🚪 Logout", use_container_width=True, key="btn_logout"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

    # Footer
    st.markdown("""
    <div style='position:absolute; bottom:20px; left:0; right:0; text-align:center;
                font-size:0.7rem; color:#2A4A6B; padding:0 16px;'>
        HealthGuard AI v1.0<br>Powered by Groq · Scikit-learn
    </div>
    """, unsafe_allow_html=True)

# ── PAGE ROUTING ──────────────────────────────────────────────────────────────
page = st.session_state.page

if page == "Dashboard":
    show_dashboard()
elif page == "Patients":
    show_patients()
elif page == "Monitoring":
    show_monitoring()
elif page == "Care Plans":
    show_care_plans()
elif page == "Analytics":
    show_analytics()
elif page == "Assistant":
    show_assistant()
elif page == "Settings":
    show_settings()
else:
    show_dashboard()
