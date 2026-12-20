"""
utils/styles.py
Custom CSS injection for the Streamlit app — dark medical theme.
"""

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@300;400;600;700;800&family=Space+Mono:wght@400;700&display=swap');

/* ── GLOBAL ── */
html, body, [class*="css"] {
    font-family: 'Nunito', sans-serif !important;
    background-color: #0F1923 !important;
    color: #E8F4FD !important;
}

.stApp { background-color: #0F1923; }

/* ── SIDEBAR ── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #111E2D 0%, #0D1720 100%) !important;
    border-right: 1px solid #1E3A5F;
}
[data-testid="stSidebar"] .stRadio > label { color: #A0C4E8 !important; }
[data-testid="stSidebar"] hr { border-color: #1E3A5F; }

/* ── METRIC CARDS ── */
.metric-card {
    background: linear-gradient(135deg, #1A2535 0%, #162030 100%);
    border: 1px solid #1E3A5F;
    border-radius: 16px;
    padding: 20px;
    text-align: center;
    transition: transform 0.2s, box-shadow 0.2s;
    margin-bottom: 10px;
}
.metric-card:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 25px rgba(0,201,167,0.15);
    border-color: #00C9A7;
}
.metric-card .value {
    font-family: 'Space Mono', monospace;
    font-size: 2.2rem;
    font-weight: 700;
    color: #00C9A7;
    line-height: 1;
}
.metric-card .label {
    font-size: 0.8rem;
    color: #7AA8CC;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    margin-top: 6px;
}
.metric-card .icon { font-size: 1.6rem; margin-bottom: 8px; }

/* ── RISK BADGES ── */
.badge { display:inline-block; padding:4px 12px; border-radius:20px; font-size:0.78rem; font-weight:700; letter-spacing:1px; }
.badge-low     { background:#003D30; color:#00C9A7; border:1px solid #00C9A7; }
.badge-moderate{ background:#3D2D00; color:#FFC75F; border:1px solid #FFC75F; }
.badge-high    { background:#3D0000; color:#FF6B6B; border:1px solid #FF6B6B; }

/* ── ALERT BOXES ── */
.alert-high {
    background: linear-gradient(90deg, rgba(255,107,107,0.15), rgba(255,107,107,0.05));
    border-left: 4px solid #FF6B6B;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 8px 0;
}
.alert-moderate {
    background: linear-gradient(90deg, rgba(255,199,95,0.15), rgba(255,199,95,0.05));
    border-left: 4px solid #FFC75F;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 8px 0;
}
.alert-low {
    background: linear-gradient(90deg, rgba(0,201,167,0.15), rgba(0,201,167,0.05));
    border-left: 4px solid #00C9A7;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 8px 0;
}

/* ── SECTION HEADERS ── */
.section-header {
    font-size: 1.3rem;
    font-weight: 800;
    color: #00C9A7;
    letter-spacing: 0.5px;
    margin: 18px 0 12px 0;
    padding-bottom: 6px;
    border-bottom: 2px solid #1E3A5F;
}

/* ── CHAT ── */
.chat-user {
    background: linear-gradient(90deg,#1A3A5C,#162D48);
    border-radius: 14px 14px 4px 14px;
    padding: 10px 16px;
    margin: 6px 0;
    border: 1px solid #1E4A7F;
    max-width: 80%;
    margin-left: auto;
}
.chat-bot {
    background: linear-gradient(90deg,#0D2A1E,#0A2016);
    border-radius: 14px 14px 14px 4px;
    padding: 10px 16px;
    margin: 6px 0;
    border: 1px solid #0D4A35;
    max-width: 85%;
}
.chat-label { font-size:0.72rem; color:#7AA8CC; margin-bottom:4px; text-transform:uppercase; letter-spacing:1px; }

/* ── INPUTS ── */
.stTextInput > div > div > input,
.stNumberInput > div > div > input,
.stSelectbox > div > div,
.stTextArea > div > div > textarea {
    background-color: #1A2535 !important;
    border: 1px solid #1E3A5F !important;
    color: #E8F4FD !important;
    border-radius: 10px !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: #00C9A7 !important;
    box-shadow: 0 0 0 2px rgba(0,201,167,0.2) !important;
}

/* ── BUTTONS ── */
.stButton > button {
    background: linear-gradient(135deg, #00C9A7, #00A88C) !important;
    color: #0F1923 !important;
    font-weight: 800 !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 10px 24px !important;
    font-family: 'Nunito', sans-serif !important;
    letter-spacing: 0.5px !important;
    transition: all 0.2s !important;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 20px rgba(0,201,167,0.35) !important;
}

/* ── TABS ── */
.stTabs [data-baseweb="tab-list"] { background-color: #1A2535; border-radius: 10px; padding: 4px; }
.stTabs [data-baseweb="tab"] { color: #7AA8CC !important; border-radius: 8px; }
.stTabs [aria-selected="true"] { background-color: #00C9A7 !important; color: #0F1923 !important; font-weight: 700 !important; }

/* ── DATAFRAME ── */
[data-testid="stDataFrame"] { border: 1px solid #1E3A5F; border-radius: 12px; overflow: hidden; }

/* ── LOGIN PAGE ── */
.login-container {
    max-width: 420px;
    margin: 0 auto;
    padding: 40px 36px;
    background: linear-gradient(145deg, #1A2535, #141F30);
    border: 1px solid #1E3A5F;
    border-radius: 24px;
    box-shadow: 0 20px 60px rgba(0,0,0,0.4), 0 0 40px rgba(0,201,167,0.05);
}
.login-logo {
    text-align: center;
    font-size: 3rem;
    margin-bottom: 8px;
}
.login-title {
    text-align: center;
    font-size: 1.6rem;
    font-weight: 800;
    color: #00C9A7;
    margin-bottom: 4px;
}
.login-subtitle {
    text-align: center;
    font-size: 0.85rem;
    color: #7AA8CC;
    margin-bottom: 28px;
}

/* ── PAGE TITLE ── */
.page-title {
    font-size: 1.8rem;
    font-weight: 800;
    color: #E8F4FD;
    margin-bottom: 4px;
}
.page-subtitle {
    font-size: 0.9rem;
    color: #7AA8CC;
    margin-bottom: 20px;
}

/* ── DIVIDER ── */
.fancy-divider {
    height: 2px;
    background: linear-gradient(90deg, transparent, #00C9A7, transparent);
    margin: 20px 0;
    border: none;
}

/* ── CARE PLAN CARD ── */
.care-plan-section {
    background: #1A2535;
    border: 1px solid #1E3A5F;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 12px;
}
.care-plan-section h4 {
    color: #00C9A7;
    font-size: 0.85rem;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    margin: 0 0 8px 0;
}
.care-plan-section p { margin: 0; color: #C8DFF0; font-size: 0.9rem; line-height: 1.6; }
</style>
"""


def inject_css():
    import streamlit as st
    st.markdown(CSS, unsafe_allow_html=True)


def metric_card(icon, value, label):
    return f"""
    <div class="metric-card">
        <div class="icon">{icon}</div>
        <div class="value">{value}</div>
        <div class="label">{label}</div>
    </div>"""


def risk_badge(label: str) -> str:
    cls = {"Low Risk": "badge-low", "Moderate Risk": "badge-moderate", "High Risk": "badge-high"}.get(label, "badge-low")
    return f'<span class="badge {cls}">{label}</span>'


def alert_box(text: str, level: str = "low") -> str:
    return f'<div class="alert-{level}">{text}</div>'


def section_header(title: str) -> str:
    return f'<div class="section-header">{title}</div>'


def care_plan_section(icon, title, content) -> str:
    return f"""
    <div class="care-plan-section">
        <h4>{icon} {title}</h4>
        <p>{content}</p>
    </div>"""
