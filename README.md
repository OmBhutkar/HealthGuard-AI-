<div align="center">

<img src="docs/assets/banner.svg" alt="HealthGuard AI" width="100%"/>

<br/>

<a href="#quick-start"><img src="https://img.shields.io/badge/Quick_start-5_min-14b8a6?style=for-the-badge&logo=rocket&logoColor=white" alt="Quick start"/></a>
<a href="docs/HealthGuard_AI_User_Guide.pdf"><img src="https://img.shields.io/badge/User_guide-PDF-6366f1?style=for-the-badge&logo=adobeacrobatreader&logoColor=white" alt="User guide PDF"/></a>
<a href="#api"><img src="https://img.shields.io/badge/REST_API-OpenAPI-22d3ee?style=for-the-badge&logo=swagger&logoColor=white" alt="API"/></a>

<br/>

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector_store-FF6B6B?style=flat-square)
![Groq](https://img.shields.io/badge/Groq-gpt--oss_·_whisper-F55036?style=flat-square)
![scikit-learn](https://img.shields.io/badge/scikit--learn-ML-F7931E?style=flat-square&logo=scikitlearn&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-4-FF6384?style=flat-square&logo=chartdotjs&logoColor=white)
![Version](https://img.shields.io/badge/version-2.0.0-0ea5e9?style=flat-square)

**Remote patient monitoring for home-care teams. Log vitals, get an explainable risk score instantly,<br/>catch deteriorating trends early, and ask an AI assistant that cites its clinical sources.**

[Features](#features) ·
[Screens](#tour) ·
[Quick start](#quick-start) ·
[Configuration](#configuration) ·
[Architecture](#architecture) ·
[Risk model](#risk-model) ·
[API](#api) ·
[Project layout](#project-layout)

</div>

---

<a id="features"></a>

## ✨ Features

<table>
<tr>
<td width="50%" valign="top">

### 🩺 Vitals monitoring
- An **explainable 0–100 risk score** that updates as you type: *Low / Moderate / High*
- **Per-vital triggers** that say *why* a score is high ("SpO₂ 88% — below 95%")
- Enter vitals with a **🎙️ voice note** (Whisper) or **free text**, e.g. *"BP 150/95, temp 101F, sugar 7.8"*, which AI turns into numbers
- **Automatic unit conversion**: °F → °C, mmol/L → mg/dL

</td>
<td width="50%" valign="top">

### 🧠 Machine learning
- **Isolation Forest** flags unusual readings in a patient's history
- **Linear-regression trends** show which vitals are rising or falling
- A **recency-weighted health score** for each patient
- **Population analytics** across all your patients

</td>
</tr>
<tr>
<td valign="top">

### 🤖 AI tools (Groq)
- **Care plans** in short bullet points, grounded in the knowledge base
- **Intervention recommendations** for every risky reading, with a rule-based fallback
- **Daily briefing** · **symptom triage** · **medication safety review**
- **Health summaries** · **medication schedules**

</td>
<td valign="top">

### 📚 RAG knowledge base
- **9 built-in home-care guides**: vitals, hypertension, diabetes, respiratory, falls, medication safety, infection, heart failure & stroke, nutrition & mental health
- **Upload your own** PDF / TXT / MD files by drag-and-drop
- Embedded in **ChromaDB**; AI answers **cite sources** like `[1]`

</td>
</tr>
<tr>
<td valign="top">

### 💬 HealthBot assistant
- **Streaming chat** that types out smoothly
- **Knows the selected patient**: vitals, conditions, medications
- **Suggested follow-up questions**, copy, and read-aloud
- Uses the local emergency number you configure (default **112**)

</td>
<td valign="top">

### 📥 Smart import, any spreadsheet
- **Any CSV or Excel layout**, not just the template
- Finds the **header row**, the **separator** and the **right sheet** on its own
- **Matches columns automatically**, with **AI mapping** for unusual names
- Splits "120/80" blood pressure, works out age from date of birth, and **skips duplicates**

</td>
</tr>
<tr>
<td valign="top">

### 📄 Reports & exports
- **PDF patient report** with vitals, trends and care plans
- **Practice summary PDF**
- **Excel export** of patients, readings, interventions and care plans

</td>
<td valign="top">

### 🔐 Security & roles
- **bcrypt** password hashing and **signed session cookies**
- Each caregiver sees **only their own patients**
- A **super admin** (credentials from `.env`) sees everyone
- Roles: Caregiver · Nurse · Doctor · Family Member

</td>
</tr>
</table>

### 🎨 A polished interface

> Light & dark themes · <kbd>Ctrl</kbd> + <kbd>K</kbd> command palette · animated charts and gauges · toasts and dialogs · responsive down to phone size · no front-end build step (plain JavaScript, Chart.js included in the repo)

---

<a id="tour"></a>

## 🗺️ A tour of the app

| Page | What you do there |
|---|---|
| 🏠 **Dashboard** | Today's AI briefing, risk distribution, high-risk patients, open interventions |
| 👥 **Patients** | Search by keyword or *meaning* (semantic), filter by risk, add/edit, **import** and export |
| 🧾 **Patient detail** | Vitals timeline, trend charts, anomalies, AI summary, medication review, PDF report |
| 📈 **Monitoring** | Log a reading: live risk preview, voice/text smart entry, AI intervention |
| 📋 **Care plans** | Generate point-wise AI care plans with sources; history per patient |
| 📊 **Analytics** | Population trends, anomaly list, intervention tracking |
| ✨ **AI assistant** | HealthBot chat, symptom triage, knowledge base manager |
| ⚙️ **Settings** | Profile, password, theme |
| 🛡️ **Admin** | System overview and user management (super admin only) |

```mermaid
flowchart LR
    A([👤 Sign in]) --> B[👥 Add or import patients]
    B --> C[📈 Log vitals<br/>by form, voice or text]
    C --> D{⚖️ Risk score}
    D -- Low --> E[✅ Keep monitoring]
    D -- Moderate / High --> F[🤖 AI intervention<br/>+ alert on dashboard]
    F --> G[📋 AI care plan]
    G --> H[📄 PDF report]
    E --> C
```

---

<a id="quick-start"></a>

## 🚀 Quick start

> **Requirements:** Python **3.11+** and a free **[Groq API key](https://console.groq.com/keys)**. The app runs without a key, but the AI features are switched off.

```bash
# 1. Get the code
git clone https://github.com/OmBhutkar/HealthGuard-AI-.git
cd HealthGuard-AI-

# 2. Create a virtual environment and install dependencies
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt        # Windows
# .venv/bin/pip install -r requirements.txt          # macOS / Linux

# 3. Configure
copy .env.example .env                               # Windows  (macOS/Linux: cp .env.example .env)
#    then open .env and set GROQ_API_KEY and ADMIN_PASSWORD

# 4. Run
.venv\Scripts\python run.py                          # macOS/Linux: .venv/bin/python run.py
```

Open **http://127.0.0.1:8000**, then either **sign up** as a caregiver or log in as the admin you set in `.env`.

<details>
<summary><b>💡 What happens on the first start?</b></summary>

- The ~80 MB embedding model (all-MiniLM-L6-v2) is downloaded once and cached.
- The built-in knowledge base is embedded into ChromaDB in the background.
- If old v1 Excel files (`data/*.xlsx`) are present, they're imported into ChromaDB automatically.

</details>

<details>
<summary><b>🧪 Want sample data?</b></summary>

Go to **Patients → Import** and upload [`healthcare_dataset_required_format.xlsx`](healthcare_dataset_required_format.xlsx), which has 200 sample patients. You can also download the example template from the import dialog, or upload **any** spreadsheet of your own.

</details>

---

<a id="configuration"></a>

## ⚙️ Configuration

All settings live in **`.env`** (never commit it; it's in `.gitignore`).

| Key | Purpose | Default |
|---|---|---|
| `GROQ_API_KEY` | Groq API key; turns on all AI features | — |
| `GROQ_MODEL` | Main model (care plans, chat, reviews) | `openai/gpt-oss-120b` |
| `GROQ_FAST_MODEL` | Fast model (briefing, extraction, follow-ups, import mapping) | `openai/gpt-oss-20b` |
| `GROQ_STT_MODEL` | Speech-to-text for voice notes | `whisper-large-v3-turbo` |
| `ADMIN_USERNAME` | Super-admin username | `Healthguard_AI` |
| `ADMIN_PASSWORD` | Super-admin password. **Admin login is disabled until you set it** | — |
| `SEMANTIC_SEARCH` | Embeddings for semantic patient search and RAG | `true` |
| `EMERGENCY_NUMBER` | Number the AI tells people to call | `112` |
| `SECRET_KEY` | Session signing key (generated and saved automatically if empty) | — |
| `CHROMA_DIR` | Where the database is stored | `data/chroma` |
| `HOST` / `PORT` / `RELOAD` | Server options for `run.py` | `127.0.0.1` / `8000` / off |

---

<a id="architecture"></a>

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph Browser["🖥️ Browser"]
        UI["Jinja2 pages + plain JS<br/>Chart.js · command palette · dark mode"]
    end

    subgraph Server["⚡ FastAPI"]
        R1["Pages router"]
        R2["Auth · Patients · Data APIs"]
        R3["AI · RAG · Assistant APIs"]
        S1["🧮 ML engine<br/>risk · anomalies · trends"]
        S2["🤖 AI service"]
        S3["📚 RAG service"]
        S4["📥 Smart importer"]
        S5["📄 Reports"]
    end

    subgraph Store["🗄️ ChromaDB (persistent)"]
        C1[("users · patients · health_logs<br/>interventions · care_plans")]
        C2[("patient_index<br/>semantic search")]
        C3[("knowledge_base<br/>RAG chunks")]
    end

    G["☁️ Groq<br/>gpt-oss-120b · gpt-oss-20b · whisper"]

    UI <-->|"JSON / streaming NDJSON"| R2 & R3
    UI <-->|HTML| R1
    R2 --> S1 & S4 & S5
    R3 --> S2 & S3
    S1 & S4 & S5 --> C1
    S3 --> C3
    R2 --> C2
    S2 <--> G
    S4 -.->|"AI column mapping"| G
```

<details>
<summary><b>🔎 How a HealthBot answer is made (RAG flow)</b></summary>

```mermaid
sequenceDiagram
    autonumber
    participant U as 👤 Caregiver
    participant A as ⚡ FastAPI
    participant K as 📚 ChromaDB knowledge base
    participant P as 🗄️ Patient data
    participant G as ☁️ Groq LLM
    U->>A: Question (+ selected patient)
    A->>K: Embed question, top-k similar chunks
    K-->>A: Guide excerpts [1] [2] [3]
    A->>P: Latest vitals, risk, conditions, meds
    A-->>U: meta event (sources)
    A->>G: System prompt + context + history
    loop Streaming
        G-->>A: tokens
        A-->>U: delta events (typed out smoothly)
    end
    A->>G: Suggest follow-up questions (fast model)
    G-->>U: Follow-up chips
```

</details>

---

<a id="risk-model"></a>

## 📐 The risk model

Each vital gets a **severity** from `0` (inside its normal range) to `1` (at or beyond its critical deviation). The score combines the **single worst vital** with the **weighted average**, so one dangerous reading can't be hidden by normal ones:

<div align="center">

**`risk = 100 × (0.65 × worst severity + 0.35 × weighted mean severity)`**

🟢 **Low** `< 30` &nbsp;·&nbsp; 🟡 **Moderate** `30 – 59` &nbsp;·&nbsp; 🔴 **High** `≥ 60`

</div>

| Vital | Normal range | Critical at | Weight |
|---|---|---|:-:|
| ❤️ Heart rate | 60 – 100 bpm | < 35 or > 150 | 1.5 |
| 🩸 Systolic BP | 90 – 120 mmHg | < 70 or > 180 | 2.0 |
| 🩸 Diastolic BP | 60 – 80 mmHg | < 40 or > 120 | 1.5 |
| 🌡️ Temperature | 36.1 – 37.2 °C | < 34.1 or > 39.2 | 1.8 |
| 🫁 SpO₂ | 95 – 100 % | < 85 | 2.5 |
| 🍬 Glucose | 70 – 140 mg/dL | < 40 or > 300 | 1.6 |
| 😣 Pain | 0 – 3 /10 | ≥ 10 | 1.2 |

On top of the score, **Isolation Forest** looks for unusual combinations once a patient has 8 or more readings, and **linear regression** on recent readings shows which way each vital is heading.

---

<a id="api"></a>

## 🔌 API

Interactive Swagger docs are at **`/api/docs`** while the app is running. All endpoints use the session cookie; caregivers only ever see their own patients.

<details>
<summary><b>📜 Endpoint overview</b></summary>

| Area | Endpoints |
|---|---|
| **Auth** `/api/auth` | `POST /login` · `POST /signup` · `POST /logout` · `GET /me` · `PUT /profile` · `POST /password` |
| **Patients** `/api/patients` | `GET /` (search, filter, sort, page) · `POST /` · `GET/PUT/DELETE /{id}` · `GET /{id}/overview` · `GET /options` · `GET /caregivers` |
| **Import** `/api/patients` | `GET /import/template` · `POST /import/preview` · `POST /import` |
| **Vitals** `/api` | `POST /vitals/preview` · `POST /vitals` · `GET /vitals` · `DELETE /vitals/{id}` |
| **Insights** `/api` | `GET /dashboard` · `GET /analytics/anomalies` · `GET /analytics/population` · `GET /interventions` · `PATCH /interventions/{id}` |
| **AI** `/api` | `POST /care-plans/generate` · `GET /care-plans/{patient_id}` · `POST /ai/summary/{id}` · `POST /ai/medication-schedule/{id}` · `POST /ai/medication-review` · `POST /ai/triage` · `POST /ai/extract-vitals` · `POST /ai/transcribe` · `GET /ai/briefing` |
| **Assistant** `/api` | `POST /assistant/chat` (streaming NDJSON) · `POST /assistant/followups` |
| **Knowledge** `/api` | `GET /knowledge` · `POST /knowledge` (upload) · `DELETE /knowledge/{id}` · `POST /knowledge/search` |
| **Files** `/api` | `GET /export/{kind}.xlsx` · `GET /reports/patient/{id}.pdf` · `GET /reports/summary.pdf` |
| **Admin** `/api` | `GET /admin/overview` · `DELETE /admin/users/{id}` |
| **Health** | `GET /api/health` |

</details>

---

<a id="project-layout"></a>

## 📁 Project layout

```text
HealthGuard-AI-/
├── 🚀 run.py                     # starts the server (uvicorn)
├── 📦 requirements.txt
├── 🔑 .env.example               # copy to .env
├── app/
│   ├── main.py                   # app setup, middleware, error pages, startup tasks
│   ├── config.py                 # settings from .env
│   ├── db.py                     # ChromaDB store + semantic patient index
│   ├── security.py               # bcrypt, sessions, role checks
│   ├── templating.py             # Jinja2 + inline SVG icons
│   ├── routers/                  # pages · auth · patients · data · ai
│   ├── services/
│   │   ├── ml_engine.py          # risk score, anomalies, trends, health score
│   │   ├── ai.py                 # Groq features (care plans, triage, chat …)
│   │   ├── rag.py                # chunking, embedding, retrieval
│   │   ├── importer.py           # smart CSV/Excel importer
│   │   ├── repo.py               # per-caregiver data access
│   │   ├── data_io.py            # Excel export, template, legacy migration
│   │   └── reports.py            # PDF reports
│   ├── knowledge/                # 📚 built-in care guides (Markdown)
│   ├── templates/                # 🖼️ Jinja2 pages
│   └── static/                   # 🎨 CSS design system, page scripts, Chart.js
├── data/                         # database lives here (not committed)
├── docs/                         # 📘 user guide PDF + README assets
├── scripts/build_docs.py         # rebuilds the user guide PDF
└── legacy_streamlit/             # the original v1 Streamlit app, for reference
```

---

## 🛠️ Tech stack

<div align="center">

| Layer | Technology |
|:-:|:-:|
| **Backend** | FastAPI · Starlette sessions · Uvicorn · Jinja2 |
| **Frontend** | Plain JavaScript · Chart.js 4 · hand-built CSS design system · SVG icons |
| **Database** | ChromaDB (persistent) · all-MiniLM-L6-v2 embeddings (ONNX) |
| **AI** | Groq · `openai/gpt-oss-120b` · `openai/gpt-oss-20b` · `whisper-large-v3-turbo` |
| **ML** | scikit-learn (IsolationForest, LinearRegression) · pandas · NumPy |
| **Files** | ReportLab (PDF) · openpyxl (Excel) · pypdf (knowledge uploads) |
| **Security** | bcrypt · signed cookies · per-caregiver data scoping |

</div>

---

## 🧭 Troubleshooting

<details>
<summary><b>AI buttons are disabled or say "AI unavailable"</b></summary>

Set `GROQ_API_KEY` in `.env` and restart. If you get "model not found", your key may not have access to the default models: change `GROQ_MODEL` / `GROQ_FAST_MODEL` to models listed in your Groq console.

</details>

<details>
<summary><b>Error mentioning <code>enable_truncation</code> on startup</b></summary>

ChromaDB's embedder needs `tokenizers` below 1.0. Run `pip install "tokenizers<1.0"` (already pinned in `requirements.txt`).

</details>

<details>
<summary><b>Can't log in as admin</b></summary>

Admin login stays off until `ADMIN_PASSWORD` is set in `.env`. Set it and restart the server.

</details>

<details>
<summary><b>Start with a fresh database</b></summary>

Stop the server and delete the `data/chroma/` folder. It's rebuilt on the next start.

</details>

---

<div align="center">

### ⚠️ Medical disclaimer

HealthGuard AI provides **decision support only**. It is **not a medical device** and does not replace professional clinical judgement.<br/>In an emergency, call your local emergency number.

<br/>

Made with ❤️ by **[Om Bhutkar](https://github.com/OmBhutkar)** · Built with FastAPI, ChromaDB & Groq

<sub>If this project helped you, consider giving it a ⭐</sub>

</div>
