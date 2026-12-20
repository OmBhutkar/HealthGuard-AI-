"""
utils/page_assistant.py
AI Health Assistant: multi-turn chatbot with patient context awareness.
"""

import streamlit as st
from utils.database import get_patients, get_health_logs, get_patient_by_id
from utils.groq_ai import chat_with_assistant
from utils.styles import section_header


def show_assistant():
    user = st.session_state.user
    uid  = user["user_id"]

    st.markdown("""
    <div class='page-title'>🤖 AI Health Assistant</div>
    <div class='page-subtitle'>Ask HealthBot anything about patient care, medications, or health trends</div>
    <hr class='fancy-divider'>
    """, unsafe_allow_html=True)

    # Initialize chat history
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Patient context selector (optional)
    patients = get_patients(uid)
    patient_context = ""
    if not patients.empty:
        options = ["None (General Chat)"] + list(patients["full_name"].values)
        selected = st.selectbox("🩺 Patient Context (optional)", options, key="chat_patient_ctx")
        if selected != "None (General Chat)":
            pid     = patients[patients["full_name"] == selected]["patient_id"].values[0]
            patient = get_patient_by_id(pid)
            logs    = get_health_logs(patient_id=pid, limit=5)
            if patient:
                patient_context = f"""
Patient: {patient['full_name']}, Age {patient['age']}, {patient['gender']}
Conditions: {patient.get('conditions','None')}
Medications: {patient.get('medications','None')}
"""
            if not logs.empty:
                latest = logs.iloc[0]
                patient_context += f"""
Latest Vitals (as of {latest.get('timestamp','N/A')}):
- Heart Rate: {latest.get('heart_rate','N/A')} bpm
- BP: {latest.get('blood_pressure_sys','N/A')}/{latest.get('blood_pressure_dia','N/A')} mmHg
- Temperature: {latest.get('temperature','N/A')}°C
- SpO2: {latest.get('oxygen_saturation','N/A')}%
- Glucose: {latest.get('glucose_level','N/A')} mg/dL
- Risk: {latest.get('risk_label','N/A')} (Score: {latest.get('risk_score','N/A')})
"""

    st.markdown("<br>", unsafe_allow_html=True)

    # Quick prompt chips
    st.markdown(section_header("💡 Quick Prompts"), unsafe_allow_html=True)
    quick_prompts = [
        "What does a high risk score mean?",
        "How to manage diabetes at home?",
        "When should I call emergency services?",
        "Explain blood pressure readings",
        "Tips for monitoring oxygen saturation",
    ]
    cols = st.columns(len(quick_prompts))
    for col, prompt in zip(cols, quick_prompts):
        with col:
            if st.button(f"💬 {prompt[:25]}...", key=f"qp_{prompt[:10]}", use_container_width=True):
                st.session_state.pending_prompt = prompt

    # Chat display
    st.markdown("<br>", unsafe_allow_html=True)
    chat_container = st.container()
    with chat_container:
        if not st.session_state.chat_history:
            st.markdown("""
            <div style='text-align:center; padding:40px; color:#4A7A9B;'>
                <div style='font-size:3rem;'>🤖</div>
                <div style='font-size:1rem; margin-top:8px;'>Hello! I'm HealthBot, your AI healthcare assistant.</div>
                <div style='font-size:0.85rem; margin-top:4px;'>Ask me anything about patient care, health metrics, or medications.</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            for msg in st.session_state.chat_history:
                if msg["role"] == "user":
                    st.markdown(f"""
                    <div class='chat-user'>
                        <div class='chat-label'>👤 You</div>
                        {msg['content']}
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <div class='chat-bot'>
                        <div class='chat-label'>🤖 HealthBot</div>
                        {msg['content'].replace(chr(10), '<br>')}
                    </div>
                    """, unsafe_allow_html=True)

    # Input area
    st.markdown("<br>", unsafe_allow_html=True)
    col_input, col_btn, col_clear = st.columns([5, 1, 1])

    with col_input:
        default_val = st.session_state.pop("pending_prompt", "")
        user_input  = st.text_input(
            "Type your message...",
            value=default_val,
            key="chat_input",
            label_visibility="collapsed",
            placeholder="Ask HealthBot anything about home healthcare..."
        )

    with col_btn:
        send = st.button("Send 📤", use_container_width=True, key="btn_send")

    with col_clear:
        if st.button("Clear 🗑️", use_container_width=True, key="btn_clear"):
            st.session_state.chat_history = []
            st.rerun()

    if send and user_input.strip():
        with st.spinner("HealthBot is thinking..."):
            response = chat_with_assistant(
                st.session_state.chat_history,
                user_input.strip(),
                patient_context
            )

        st.session_state.chat_history.append({"role": "user", "content": user_input.strip()})
        st.session_state.chat_history.append({"role": "assistant", "content": response})

        # Keep last 20 messages
        if len(st.session_state.chat_history) > 20:
            st.session_state.chat_history = st.session_state.chat_history[-20:]

        st.rerun()
