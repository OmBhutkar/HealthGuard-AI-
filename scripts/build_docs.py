"""
Build the HealthGuard AI user guide PDF.

    .venv\\Scripts\\python scripts\\build_docs.py

Output: docs/HealthGuard_AI_User_Guide.pdf
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "HealthGuard_AI_User_Guide.pdf"

TEAL = colors.HexColor("#0D9488")
TEAL_SOFT = colors.HexColor("#E6F7F5")
INDIGO = colors.HexColor("#6366F1")
INDIGO_SOFT = colors.HexColor("#EEF0FE")
AMBER = colors.HexColor("#B45309")
AMBER_SOFT = colors.HexColor("#FEF6E4")
RED = colors.HexColor("#B91C1C")
RED_SOFT = colors.HexColor("#FDECEC")
INK = colors.HexColor("#0F172A")
TEXT2 = colors.HexColor("#475569")
MUTED = colors.HexColor("#8B98AD")
LINE = colors.HexColor("#E2E8F0")
SOFT = colors.HexColor("#F8FAFC")

PAGE_W, PAGE_H = A4
M = 20 * mm
CW = PAGE_W - 2 * M

S = {
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=colors.white),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=TEAL, spaceBefore=12, spaceAfter=5),
    "h3": ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=INK, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=14.2, textColor=INK, spaceAfter=5),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8.4, leading=11.5, textColor=TEXT2),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.8, leading=12, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8.8, leading=12, textColor=INK),
    "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=TEXT2),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=8.6, leading=12, textColor=INK),
    "toc": ParagraphStyle("toc", fontName="Helvetica", fontSize=11, leading=16, textColor=INK),
    "num": ParagraphStyle("num", fontName="Helvetica-Bold", fontSize=9.5, leading=14, textColor=colors.white, alignment=TA_CENTER),
}


def P(text, style="body"):
    return Paragraph(text, S[style] if isinstance(style, str) else style)


def section(n: int, title: str, intro: str | None = None):
    bar = Table([[Paragraph(f"{n:02d}", ParagraphStyle("n", parent=S["h1"], textColor=colors.HexColor("#99F6E4"))),
                  Paragraph(escape(title), S["h1"])]],
                colWidths=[16 * mm, CW - 16 * mm], rowHeights=[14 * mm])
    bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#0B7C72")),
        ("BACKGROUND", (1, 0), (1, 0), TEAL),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("LINEBELOW", (0, 0), (-1, 0), 2.5, INDIGO),
    ]))
    out = [bar, Spacer(1, 8)]
    if intro:
        out.append(P(intro))
    return out


def table(header, rows, widths, first_bold=True):
    data = [[P(escape(h).upper(), "th") for h in header]]
    for r in rows:
        data.append([P(c, "cellb" if (i == 0 and first_bold) else "cell") for i, c in enumerate(r)])
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    st = [
        ("BACKGROUND", (0, 0), (-1, 0), SOFT),
        ("LINEBELOW", (0, 0), (-1, 0), 1, TEAL),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    for i in range(2, len(data), 2):
        st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#FCFDFE")))
    t.setStyle(TableStyle(st))
    return t


def steps(items):
    rows = []
    for i, (title, text) in enumerate(items, 1):
        badge = Table([[P(str(i), "num")]], colWidths=[7 * mm], rowHeights=[7 * mm])
        badge.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), INDIGO), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("ROUNDEDCORNERS", [3, 3, 3, 3]), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        rows.append([badge, P(f"<b>{title}</b><br/>{text}")])
    t = Table(rows, colWidths=[11 * mm, CW - 11 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return t


def callout(kind, text):
    color, bg, label = {"tip": (TEAL, TEAL_SOFT, "TIP"), "note": (INDIGO, INDIGO_SOFT, "NOTE"),
                        "warn": (AMBER, AMBER_SOFT, "IMPORTANT"), "danger": (RED, RED_SOFT, "SAFETY")}[kind]
    t = Table([[P(f'<font color="{color.hexval().replace("0x", "#")}"><b>{label}</b></font>  {text}')]],
              colWidths=[CW], hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("LINEBEFORE", (0, 0), (0, -1), 3, color),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return KeepTogether([Spacer(1, 4), t, Spacer(1, 6)])


def code(lines):
    t = Table([[P("<br/>".join(escape(l).replace(" ", "&nbsp;") for l in lines), "code")]], colWidths=[CW], hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")), ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 7),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return KeepTogether([t, Spacer(1, 6)])


def bullets(items):
    return [P(f"<bullet>&bull;</bullet>{t}", ParagraphStyle("b", parent=S["body"], leftIndent=12, bulletIndent=2, spaceAfter=3))
            for t in items]


# ── Page decorations ─────────────────────────────────────────────────────────────────

def cover(c, doc):
    c.saveState()
    c.setFillColor(TEAL)
    c.rect(0, PAGE_H * 0.42, PAGE_W, PAGE_H * 0.58, fill=1, stroke=0)
    c.setFillColor(INDIGO)
    c.rect(0, PAGE_H * 0.42 - 6, PAGE_W, 6, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#14B8A6"))
    c.circle(PAGE_W - 30 * mm, PAGE_H - 30 * mm, 70 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#0F9F92"))
    c.circle(PAGE_W - 10 * mm, PAGE_H * 0.5, 40 * mm, fill=1, stroke=0)
    # ECG line
    c.setStrokeColor(colors.white)
    c.setLineWidth(2.2)
    y = PAGE_H * 0.52
    pts = [(M, y), (70 * mm, y), (78 * mm, y + 16 * mm), (86 * mm, y - 12 * mm), (94 * mm, y + 6 * mm),
           (100 * mm, y), (PAGE_W - M, y)]
    p = c.beginPath()
    p.moveTo(*pts[0])
    for pt in pts[1:]:
        p.lineTo(*pt)
    c.drawPath(p, stroke=1, fill=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M, PAGE_H - 28 * mm, "HEALTHGUARD AI")
    c.setFont("Helvetica-Bold", 38)
    c.drawString(M, PAGE_H * 0.70, "HealthGuard AI")
    c.setFont("Helvetica", 17)
    c.drawString(M, PAGE_H * 0.70 - 12 * mm, "User Guide & Feature Reference")
    c.setFont("Helvetica", 10.5)
    c.drawString(M, PAGE_H * 0.70 - 22 * mm, "AI-powered home healthcare platform  |  FastAPI  ·  ChromaDB  ·  Groq LLM")
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(M, PAGE_H * 0.33, "Version 2.0")
    c.setFont("Helvetica", 10.5)
    c.setFillColor(TEXT2)
    c.drawString(M, PAGE_H * 0.33 - 7 * mm, "December 2026")
    lines = ["Monitor vital signs with an explainable risk score",
             "Detect anomalies and trends with machine learning",
             "Generate care plans grounded in clinical guidance (RAG)",
             "Ask a patient-aware AI assistant, by text or voice"]
    c.setFont("Helvetica", 10)
    for i, l in enumerate(lines):
        yy = PAGE_H * 0.24 - i * 7 * mm
        c.setFillColor(TEAL)
        c.circle(M + 2, yy + 3, 2.2, fill=1, stroke=0)
        c.setFillColor(INK)
        c.drawString(M + 9, yy, l)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8)
    c.drawString(M, 14 * mm, "For caregivers, nurses, doctors and administrators. Not a substitute for professional medical judgement.")
    c.restoreState()


def page(c, doc):
    c.saveState()
    c.setFillColor(TEAL)
    c.rect(0, PAGE_H - 5, PAGE_W, 5, fill=1, stroke=0)
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(INK)
    c.drawString(M, PAGE_H - 13 * mm, "HealthGuard AI")
    c.setFont("Helvetica", 8.5)
    c.setFillColor(MUTED)
    c.drawRightString(PAGE_W - M, PAGE_H - 13 * mm, "User Guide  ·  v2.0")
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(M, PAGE_H - 15.5 * mm, PAGE_W - M, PAGE_H - 15.5 * mm)
    c.line(M, 13 * mm, PAGE_W - M, 13 * mm)
    c.setFont("Helvetica", 7.8)
    c.drawString(M, 8.5 * mm, "HealthGuard AI 2.0  —  informational software, not a medical device")
    c.setFillColor(TEAL)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawRightString(PAGE_W - M, 8.5 * mm, f"Page {doc.page}")
    c.restoreState()


# ── Content ──────────────────────────────────────────────────────────────────────────

SECTIONS = ["Introduction & what's new", "Installation & first run", "Signing in & roles",
            "Recommended daily workflow", "Feature reference", "How the AI & ML work",
            "Data & storage", "Troubleshooting", "Safety disclaimer"]


def build():
    story = [NextPageTemplate("body"), PageBreak()]

    # TOC
    story.append(P("Contents", ParagraphStyle("t", parent=S["h2"], fontSize=20, leading=24, textColor=INK, spaceAfter=12)))
    toc_rows = [[P(f'<font color="#0D9488"><b>{i:02d}</b></font>', "toc"), P(t, "toc")] for i, t in enumerate(SECTIONS, 1)]
    tt = Table(toc_rows, colWidths=[14 * mm, CW - 14 * mm], hAlign="LEFT")
    tt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 7),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story += [tt, Spacer(1, 14)]
    story.append(callout("tip", "Press <b>Ctrl + K</b> (or <b>/</b>) anywhere in the app to search patients and jump to any page."))
    story.append(PageBreak())

    # 1 Intro
    story += section(1, "Introduction & what's new",
                     "HealthGuard AI helps home-care teams monitor patients remotely, spot deterioration early and plan "
                     "care with the help of machine learning and large language models. Version 2.0 is a complete rewrite "
                     "of the original Streamlit prototype.")
    story.append(table(["Area", "What changed in 2.0"], [
        ["Platform", "Rebuilt on <b>FastAPI</b> with a fast, responsive web interface (light and dark themes, mobile layout, smooth animations)."],
        ["Storage", "Excel files replaced by <b>ChromaDB</b>, a persistent embedded database that also powers semantic search and RAG. Existing Excel data is migrated automatically."],
        ["Risk model", "Corrected scoring: a single critical vital now produces High Risk (the old formula could never exceed about 58/100)."],
        ["Trends", "Trend direction is computed on chronological data (v1 analysed newest-first, inverting the result)."],
        ["RAG", "A clinical knowledge base of built-in home-care guides plus your own uploaded documents grounds AI answers, with citations."],
        ["New AI tools", "Daily AI briefing, symptom triage, medication safety review, smart vitals extraction, voice notes (Whisper), follow-up suggestions."],
        ["Security", "API key moved to a private .env file, self-registration as Admin removed, signed session cookies, bcrypt passwords."],
        ["Reports", "Printable PDF patient reports and practice summaries; Excel exports of every dataset."],
    ], [30 * mm, CW - 30 * mm]))

    # 2 Install
    story += [PageBreak()] + section(2, "Installation & first run")
    story.append(P("<b>Requirements:</b> Python 3.11 (3.10+ works), an internet connection for the Groq API, and a Groq API key."))
    story.append(steps([
        ("Create a virtual environment", "Open a terminal in the project folder and run the commands below."),
        ("Install dependencies", "This installs FastAPI, ChromaDB, scikit-learn, the Groq SDK and ReportLab."),
        ("Configure .env", "Copy <font name='Courier'>.env.example</font> to <font name='Courier'>.env</font> and fill in your values (table below)."),
        ("Start the server", "Run <font name='Courier'>python run.py</font> and open <b>http://127.0.0.1:8000</b> in your browser."),
    ]))
    story.append(code(["python -m venv .venv",
                       ".venv\\Scripts\\pip install -r requirements.txt",
                       "copy .env.example .env      (then edit .env)",
                       ".venv\\Scripts\\python run.py"]))
    story.append(table(["Setting", "Purpose", "Default / example"], [
        ["GROQ_API_KEY", "Your Groq API key. Required for all AI features.", "gsk_..."],
        ["GROQ_MODEL", "Main model for care plans, chat, summaries, triage.", "openai/gpt-oss-120b"],
        ["GROQ_FAST_MODEL", "Faster model for briefings, extraction, follow-ups.", "openai/gpt-oss-20b"],
        ["GROQ_STT_MODEL", "Speech-to-text model for voice notes.", "whisper-large-v3-turbo"],
        ["ADMIN_USERNAME / ADMIN_PASSWORD", "Built-in super-administrator login.", "Healthguard_AI / (change me)"],
        ["SEMANTIC_SEARCH", "Enable embeddings for semantic search and RAG.", "true"],
        ["EMERGENCY_NUMBER", "Number the AI tells caregivers to call.", "112"],
        ["SECRET_KEY", "Session signing key. Auto-generated if empty.", "(blank)"],
    ], [46 * mm, 78 * mm, CW - 124 * mm]))
    story.append(callout("note", "On the very first start the app downloads the ~80 MB <b>all-MiniLM-L6-v2</b> embedding model "
                         "once (cached afterwards). Semantic search and the knowledge base show as loading until it finishes; "
                         "everything else works immediately."))
    story.append(callout("tip", "If the <font name='Courier'>data/</font> folder contains Excel files from version 1 "
                         "(users, patients, health_logs, interventions, care_plans), they are imported into ChromaDB "
                         "automatically on the first start. Old logins keep working with the same passwords."))
    story.append(callout("warn", "Keep <font name='Courier'>.env</font> private. Never commit it or share your API key; "
                         "rotate the key in the Groq console if it has been exposed."))

    # 3 Roles
    story += [PageBreak()] + section(3, "Signing in & roles",
                                     "Open the app and choose <b>Create account</b> or <b>Sign in</b>. You can sign in with either your username or your email.")
    story.append(table(["Role", "Who it is for", "Data access"], [
        ["Caregiver / Nurse / Doctor / Family Member", "Self-registered accounts. The role is shown on profiles and reports.",
         "Sees only the patients they created or imported, and those patients' readings, plans and interventions."],
        ["Super administrator", "Built-in account configured in .env (cannot self-register).",
         "Sees all data, assigns patients to caregivers, manages users, opens the Admin console and exports everything."],
    ], [48 * mm, 56 * mm, CW - 104 * mm]))
    story.append(P("Passwords must be at least 8 characters and are stored as bcrypt hashes. Sessions last 12 hours; "
                   "use the sign-out button in the sidebar on shared computers. You can update your name, email and "
                   "password in <b>Settings</b>."))

    # 4 Workflow
    story += [Spacer(1, 6)] + section(4, "Recommended daily workflow")
    story.append(steps([
        ("Read the dashboard briefing", "The AI daily briefing summarises your caseload and names the patients to prioritise today."),
        ("Check 'Needs attention'", "Patients whose latest reading is Moderate or High risk are listed, highest first. Click one to open the profile."),
        ("Log vitals", "Open <b>Monitoring</b>, pick the patient and enter readings by typing, dictating a <b>voice note</b>, or pasting a "
                       "free-text note that <b>Smart fill</b> turns into numbers. The risk gauge updates live as you type."),
        ("Trigger an intervention", "For a concerning reading choose <b>Save &amp; get AI intervention</b>. You receive step-by-step "
                                    "actions, saved to the patient's intervention timeline."),
        ("Update the care plan", "From the profile or <b>Care Plans</b>, generate a personalised plan grounded in the knowledge base."),
        ("Ask the assistant", "Use <b>AI Assistant</b> with the patient selected for questions; answers cite clinical guides and use the patient's real data."),
        ("Share a report", "Download the patient's <b>PDF report</b> or a practice summary for the doctor or family."),
    ]))

    # 5 Features
    story += [PageBreak()] + section(5, "Feature reference")

    def feat(title, intro, rows):
        out = [P(title, "h2")]
        if intro:
            out.append(P(intro))
        if rows:
            out.append(table(["Feature", "How to use it"], rows, [42 * mm, CW - 42 * mm]))
        return out

    story += feat("5.1  Dashboard", "Your home page: a gradient hero with today's numbers and quick actions.", [
        ["AI daily briefing", "Generated by the fast model from your stats, at-risk patients and open interventions. Cached for 30 minutes; click <b>Regenerate</b> for a fresh one."],
        ["KPI cards", "Total patients, high-risk patients, open interventions and ML anomalies, with animated counters."],
        ["Risk distribution", "Doughnut chart of Low / Moderate / High readings."],
        ["Risk trend", "Daily average and peak risk score for up to 30 days."],
        ["Needs attention", "Patients whose latest reading is Moderate or High, sorted by score."],
        ["Recent readings &amp; interventions", "Latest activity; click any row to open the patient."],
        ["Health score chart", "Horizontal bars, lowest score first. Click a bar to open that patient."],
        ["Summary PDF", "Practice summary report of risk distribution, patients and interventions."],
    ])
    story += feat("5.2  Patients", None, [
        ["Search", "Type names, IDs, phone numbers, conditions, medications or cities. If few exact matches exist, <b>AI semantic search</b> adds "
                   "patients whose profile means the same thing (for example 'elderly diabetic in Pune'); an <b>AI hybrid/semantic</b> badge appears."],
        ["Filters &amp; sorting", "Filter by latest risk (High, Moderate, Low, No data). Sort by name, highest risk, lowest health score, most recent reading or age."],
        ["Add / edit / delete", "<b>Add patient</b> opens a form (only name and age are required). After adding, you are taken straight to Monitoring to log first vitals. "
                                "Deleting a patient also removes their readings, plans and interventions (with confirmation)."],
        ["Import", "Click <b>Import</b>, drop an .xlsx/.xls/.csv file (max 5 MB). Columns are auto-mapped (e.g. name, phone, sex, medication). "
                   "You see a preview before importing; duplicates (same name + phone) are skipped. Download the template from the import dialog."],
        ["Export", "Download all your patients as an Excel workbook."],
    ])
    story += feat("5.3  Patient profile", "Header with avatar, conditions, health-score ring and quick actions (Log vitals, Care plan, Ask AI, PDF report).", [
        ["Overview tab", "Vital trend chart: choose heart rate, blood pressure, SpO2, temperature, glucose, weight or risk score. The green band is the normal range; "
                         "red points are ML anomalies. Also shows the latest reading tiles (abnormal values highlighted) and regression trends."],
        ["Readings", "Every reading with risk label and anomaly flag. Delete mistaken entries."],
        ["Care plan", "The latest plan as eight colour-coded sections, with a Regenerate shortcut."],
        ["Interventions", "Timeline of AI interventions. Change status between Pending, Active and Resolved."],
        ["AI insights", "<b>Health summary</b> (narrative of status, trends, focus areas), <b>Medication schedule</b> (Morning/Afternoon/Evening/Night), and "
                        "<b>Medication safety review</b>: interactions with severity, drug-condition cautions, what to monitor and questions for the doctor. "
                        "Add an over-the-counter drug to check it against the current list."],
    ])
    story += feat("5.4  Remote monitoring", None, [
        ["Patient picker", "Searchable picker (name, ID, phone, condition). Links such as /monitoring?patient=P0001 preselect a patient."],
        ["Vital tiles", "Heart rate, BP, temperature, SpO2, glucose, weight and a pain slider. Each tile turns amber or red when out of range."],
        ["Live risk gauge", "Risk score 0-100 and label recalculated as you type, with a list of triggers explaining every abnormal value."],
        ["Voice note", "Click the microphone, speak (e.g. 'BP 150 over 95, pulse 88, temperature 101 Fahrenheit'), click again. Whisper transcribes it and Smart fill extracts the values."],
        ["Smart fill", "Paste any free-text note; the AI extracts vitals and converts units (Fahrenheit to Celsius, mmol/L glucose x 18, pounds to kg)."],
        ["Save reading", "Stores the reading with its risk score. High-risk results prompt you to trigger an intervention."],
        ["Save &amp; get AI intervention", "Saves and asks the AI for 3-5 prioritised actions. If AI is unavailable, a rule-based recommendation is saved instead (status Pending)."],
    ])
    story += feat("5.5  Care plans", None, [
        ["Generate", "Pick a patient; vitals are pre-filled from the latest reading. Optionally add a <b>focus</b> (e.g. 'fall prevention, low appetite'). "
                     "With <b>Use knowledge base</b> on, relevant guide excerpts are retrieved and the plan lists them as sources."],
        ["Plan sections", "Clinical assessment, goals, medications, diet, activity, monitoring, follow-up and notes."],
        ["History", "Every generated plan is kept; previous versions can be viewed or deleted."],
        ["PDF", "The patient PDF report includes the current plan."],
    ])
    story += feat("5.6  AI Assistant (HealthBot)", None, [
        ["Streaming chat", "Answers appear word by word. Markdown lists, bold text and tables are rendered."],
        ["Patient context", "Select a patient to inject their profile, latest vitals, trends, care plan and interventions into the conversation."],
        ["Citations", "With the knowledge base enabled, answers cite guides as [1], [2]; the sources are listed under each answer."],
        ["Follow-ups", "Three suggested next questions appear after each answer; click one to ask it."],
        ["Voice input", "Use the microphone in the composer to dictate a question."],
        ["Symptom triage", "Describe symptoms; the AI returns urgency (<b>Emergency</b>, <b>Urgent</b>, <b>Routine</b>, <b>Self-care</b>), possible causes, immediate actions, red flags and what to monitor."],
        ["Knowledge base", "Browse the built-in guides, upload your own PDF / TXT / Markdown protocols (max 10 MB), test retrieval with a search, and delete your uploads."],
    ])
    story += feat("5.7  Analytics, Settings, Admin &amp; navigation", None, [
        ["Analytics", "Population view (age bands, gender, top conditions, 60-day risk trend), anomaly table with explanations, intervention management with status filters, and Excel/PDF exports."],
        ["Settings", "Edit profile, change password, see your statistics, switch theme and view AI/system status."],
        ["Admin console", "Super admin only: record counts, all users with patient counts, delete users, unassigned patients, full database export."],
        ["Command palette", "<b>Ctrl + K</b> or <b>/</b> opens a search over patients, quick actions and pages. Use arrow keys and Enter."],
        ["Theme", "Moon/sun button in the top bar toggles light and dark mode (remembered per browser)."],
    ])

    # 6 AI/ML
    story += [PageBreak()] + section(6, "How the AI & ML work")
    story.append(P("Risk scoring", "h2"))
    story.append(P("Each vital receives a <b>severity</b> between 0 (inside the normal range) and 1 (at or beyond a critical "
                   "deviation from the range). The overall score blends the single worst vital with the weighted average, so "
                   "one critical value is enough to flag a patient while several mild deviations still add up:"))
    story.append(code(["risk = 100 x (0.65 x worst_severity + 0.35 x weighted_mean_severity)",
                       "label:  < 30 Low Risk   |   30-59 Moderate Risk   |   >= 60 High Risk"]))
    story.append(table(["Vital", "Normal range", "Weight", "Critical when"], [
        ["Heart rate", "60-100 bpm", "1.5", "25 below or 50 above range"],
        ["Systolic BP", "90-120 mmHg", "2.0", "20 below or 60 above range"],
        ["Diastolic BP", "60-80 mmHg", "1.5", "20 below or 40 above range"],
        ["Temperature", "36.1-37.2 °C", "1.8", "2.0 °C outside range"],
        ["SpO2", "95-100 %", "2.5", "10 points below range"],
        ["Glucose", "70-140 mg/dL", "1.6", "30 below or 160 above range"],
        ["Pain", "0-3 /10", "1.2", "7 above range (10/10)"],
    ], [34 * mm, 34 * mm, 18 * mm, CW - 86 * mm]))
    story.append(callout("note", "Example: SpO2 77%, temperature 40 °C and BP 160/150 now scores about <b>91 (High Risk)</b>; the v1 formula rated the same reading 33.7 (Moderate)."))
    story.append(P("Machine learning", "h2"))
    story += bullets([
        "<b>Anomaly detection</b> - Isolation Forest (150 trees, contamination 0.1) on standardised heart rate, BP, temperature, SpO2 and glucose. Runs when at least 8 readings exist; flags unusual combinations even when each value looks acceptable alone.",
        "<b>Trend analysis</b> - linear regression over chronological readings; reports direction (increasing / decreasing / stable, threshold 0.5% of the mean per reading), slope and percent change. Needs 3+ readings.",
        "<b>Health score</b> - 100 minus the recency-weighted mean risk score (recent readings count up to twice as much).",
    ])
    story.append(P("Retrieval-Augmented Generation (RAG)", "h2"))
    story += bullets([
        "Built-in guides (vital signs, hypertension, diabetes, respiratory care, falls, medication safety, infection/sepsis, heart failure/stroke, nutrition and mental health) plus your uploads are split into ~900-character chunks with overlap.",
        "Chunks are embedded with <b>all-MiniLM-L6-v2</b> and stored in the ChromaDB <font name='Courier'>knowledge_base</font> collection.",
        "Each question is embedded and the most similar chunks (cosine similarity, top-k) are added to the prompt; the model cites them as [n].",
        "The same embeddings power semantic patient search via the <font name='Courier'>patient_index</font> collection.",
    ])
    story.append(P("Models", "h2"))
    story.append(table(["Task", "Model (default)"], [
        ["Care plans, chat, summaries, triage, medication review, interventions", "openai/gpt-oss-120b via Groq (low reasoning effort)"],
        ["Daily briefing, smart vitals extraction, follow-up suggestions", "openai/gpt-oss-20b via Groq"],
        ["Voice notes", "whisper-large-v3-turbo via Groq"],
        ["Embeddings", "all-MiniLM-L6-v2 (local ONNX, via ChromaDB)"],
    ], [92 * mm, CW - 92 * mm]))

    # 7 Data
    story += [PageBreak()] + section(7, "Data & storage")
    story.append(P("All data lives in a persistent ChromaDB database in <font name='Courier'>data/chroma</font>."))
    story.append(table(["Collection", "Contents"], [
        ["users", "Accounts (username, email, bcrypt hash, role, timestamps)"],
        ["patients", "Patient profiles, owned by a caregiver"],
        ["health_logs", "Vital-sign readings with risk score and label"],
        ["interventions", "AI / rule-based interventions with status"],
        ["care_plans", "Every generated care plan (history kept)"],
        ["patient_index", "Embeddings of patient profiles for semantic search"],
        ["knowledge_base", "Embedded chunks of built-in and uploaded documents"],
    ], [38 * mm, CW - 38 * mm]))
    story += bullets([
        "<b>Backup:</b> stop the server and copy the whole <font name='Courier'>data/chroma</font> folder (plus <font name='Courier'>.env</font>).",
        "<b>Exports:</b> Excel workbooks from Patients, Analytics and the Admin console; PDF reports per patient and for the practice.",
        "<b>Legacy data:</b> the original Excel files are left untouched in <font name='Courier'>data/</font>.",
    ])

    # 8 Troubleshooting
    story += [Spacer(1, 8)] + section(8, "Troubleshooting")
    story.append(table(["Symptom", "What to do"], [
        ["Top bar shows 'AI offline'", "GROQ_API_KEY is missing in .env. Add it and restart."],
        ["'API key was rejected'", "The key is invalid or revoked. Create a new key in the Groq console."],
        ["'Configured AI model is unavailable'", "Groq retired the model. List available models and update GROQ_MODEL / GROQ_FAST_MODEL."],
        ["'Rate-limited'", "Free-tier limits were reached. Wait a minute and retry."],
        ["Knowledge base says loading", "The embedding model is downloading on first start (needs internet). Check the console log; restart if the download was interrupted."],
        ["Semantic search badge never appears", "Normal when keyword search already finds 5+ matches. Otherwise confirm SEMANTIC_SEARCH=true."],
        ["Microphone does nothing", "Allow microphone access for the site in the browser. Voice requires localhost or HTTPS."],
        ["'Address already in use'", "Another program uses port 8000. Stop it or run <font name='Courier'>uvicorn app.main:app --port 8001</font>."],
        ["Start over with a clean database", "Stop the server and delete <font name='Courier'>data/chroma</font>. On next start the legacy Excel files are migrated again."],
    ], [52 * mm, CW - 52 * mm]))

    # 9 Safety
    story += [Spacer(1, 8)] + section(9, "Safety disclaimer")
    story.append(callout("danger", "HealthGuard AI provides decision support for informational purposes only. It is not a medical "
                         "device and does not diagnose, treat or replace a qualified clinician. AI output can be wrong: always "
                         "verify recommendations, especially medication advice, with the treating physician or pharmacist. In an "
                         "emergency call your local emergency number (112 by default) immediately - do not wait for the app."))
    story.append(P("Protect patient privacy: use strong passwords, keep the server on a trusted network, restrict access to "
                   "the data folder and .env file, and follow local health-data regulations.", "small"))
    return story


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=M, rightMargin=M, topMargin=22 * mm, bottomMargin=19 * mm,
                          title="HealthGuard AI - User Guide", author="HealthGuard AI", subject="User guide v2.0")
    frame = Frame(M, 19 * mm, CW, PAGE_H - 41 * mm, id="f")
    doc.addPageTemplates([PageTemplate(id="cover", frames=[frame], onPage=cover),
                          PageTemplate(id="body", frames=[frame], onPage=page)])
    doc.build(build())
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
