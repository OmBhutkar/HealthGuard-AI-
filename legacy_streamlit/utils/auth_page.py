"""
utils/auth_page.py
Renders Login and Signup UI. Returns session state updates.
"""

import streamlit as st
from utils.database import register_user, login_user
from utils.styles import inject_css


def show_auth():
    """
    Renders the full login / signup screen.
    Sets st.session_state.user on success.
    """
    inject_css()

    # Center the card
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        st.markdown("""
        <div style='text-align:center; padding: 30px 0 10px 0;'>
            <div style='font-size:3.5rem;'>🏥</div>
            <div style='font-size:2rem; font-weight:800; color:#00C9A7; margin:4px 0;'>HealthGuard AI</div>
            <div style='font-size:0.9rem; color:#7AA8CC; margin-bottom:28px;'>
                AI-Powered Home Healthcare Platform
            </div>
        </div>
        """, unsafe_allow_html=True)

        tab_login, tab_signup = st.tabs(["🔐  Login", "📝  Sign Up"])

        # ── LOGIN ─────────────────────────────────────────────────────────
        with tab_login:
            st.markdown("<br>", unsafe_allow_html=True)
            username = st.text_input("Username", key="login_user", placeholder="Enter your username")
            password = st.text_input("Password", type="password", key="login_pass", placeholder="Enter your password")
            st.markdown("<br>", unsafe_allow_html=True)

            if st.button("Login  →", use_container_width=True, key="btn_login"):
                if not username or not password:
                    st.error("Please fill in all fields.")
                else:
                    ok, user = login_user(username, password)
                    if ok:
                        st.session_state.user = user
                        st.session_state.page = "Dashboard"
                        st.success(f"Welcome back, {user['full_name']}! 👋")
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")

            st.markdown("""
            <div style='text-align:center; margin-top:16px; font-size:0.8rem; color:#4A7A9B;'>
                Demo: register first, then login with your credentials
            </div>
            """, unsafe_allow_html=True)

        # ── SIGNUP ────────────────────────────────────────────────────────
        with tab_signup:
            st.markdown("<br>", unsafe_allow_html=True)
            full_name = st.text_input("Full Name", key="reg_name", placeholder="Dr. Jane Smith")
            email     = st.text_input("Email Address", key="reg_email", placeholder="jane@example.com")
            s_user    = st.text_input("Username", key="reg_user", placeholder="Choose a username")
            role      = st.selectbox("Role", ["Caregiver", "Nurse", "Doctor", "Admin"], key="reg_role")
            s_pass    = st.text_input("Password", type="password", key="reg_pass", placeholder="Min 6 characters")
            s_pass2   = st.text_input("Confirm Password", type="password", key="reg_pass2", placeholder="Repeat password")
            st.markdown("<br>", unsafe_allow_html=True)

            if st.button("Create Account  →", use_container_width=True, key="btn_signup"):
                if not all([full_name, email, s_user, s_pass, s_pass2]):
                    st.error("Please fill in all fields.")
                elif len(s_pass) < 6:
                    st.error("Password must be at least 6 characters.")
                elif s_pass != s_pass2:
                    st.error("Passwords do not match.")
                else:
                    ok, result = register_user(s_user, email, s_pass, full_name, role)
                    if ok:
                        st.success(f"Account created! Your ID: **{result}** — Please login.")
                    else:
                        st.error(result)

        # Footer
        st.markdown("""
        <div style='text-align:center; margin-top:40px; font-size:0.75rem; color:#2A4A6B;'>
            HealthGuard AI © 2025 · Powered by Groq LLM + Scikit-learn
        </div>
        """, unsafe_allow_html=True)
