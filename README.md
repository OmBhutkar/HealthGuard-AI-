# HealthGuard AI 2.0 — Home Healthcare Platform

AI- and ML-powered remote patient monitoring for home-care teams. It's built with **FastAPI**, uses **ChromaDB** for storage and semantic search, and calls **Groq** LLMs.

📘 **User guide (PDF):** [docs/HealthGuard_AI_User_Guide.pdf](docs/HealthGuard_AI_User_Guide.pdf). Rebuild it with `python scripts/build_docs.py`.

## Features

- **Vitals monitoring:** an explainable 0–100 risk score that updates live, with per-vital triggers. You can enter vitals with voice notes (Whisper) or as free text that AI "smart fill" turns into numbers.
- **Machine learning:**
  - Isolation Forest anomaly detection
  - Linear-regression trends
  - A recency-weighted health score
- **RAG knowledge base:** built-in clinical home-care guides plus your own uploaded PDF/TXT/MD files. They are embedded in ChromaDB, and AI answers cite them.
- **AI tools:**
  - Care plans grounded in the knowledge base
  - Intervention recommendations, with a rule-based fallback
  - Daily briefing
  - Symptom triage
  - Medication safety review
  - Health summaries
  - Medication schedules
  - A streaming, patient-aware chat assistant with follow-up suggestions
- **Patients:** keyword and semantic search, filters and sorting, add/edit/delete, Excel/CSV import with column auto-mapping, Excel export.
- **Reports:** PDF patient reports and a practice summary PDF.
- **UI:** responsive, light and dark themes, a Ctrl+K command palette, charts (Chart.js) and animations.
- **Security:**
  - Passwords hashed with bcrypt
  - Signed session cookies
  - Each caregiver sees only their own patients
  - A built-in super admin
  - Secrets kept in `.env`

## Tech stack

| Layer | Technology |
|---|---|
| API / web | FastAPI, Starlette sessions, Jinja2 templates, vanilla JS, Chart.js |
| Storage | ChromaDB (persistent), with all-MiniLM-L6-v2 embeddings |
| AI | Groq: `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `whisper-large-v3-turbo` |
| ML | scikit-learn (IsolationForest, LinearRegression), pandas, numpy |
| Reports | ReportLab, openpyxl |

## Quick start

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt     # Windows (use .venv/bin/pip on macOS/Linux)
copy .env.example .env                            # then edit .env
.venv\Scripts\python run.py                       # → http://127.0.0.1:8000
```

The first start does two one-time things:

- It downloads the ~80 MB embedding model.
- If `data/*.xlsx` files from v1 exist, it imports them into ChromaDB.

Interactive API docs are at **http://127.0.0.1:8000/api/docs**.

## Configuration (`.env`)

| Key | Description | Default |
|---|---|---|
| `GROQ_API_KEY` | Groq API key (required for AI features) | — |
| `GROQ_MODEL` | Main LLM | `openai/gpt-oss-120b` |
| `GROQ_FAST_MODEL` | Fast LLM (briefing, extraction, follow-ups) | `openai/gpt-oss-20b` |
| `GROQ_STT_MODEL` | Speech-to-text | `whisper-large-v3-turbo` |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | Built-in super-admin login | `Healthguard_AI` / *(none — admin login is disabled until you set it)* |
| `SEMANTIC_SEARCH` | Turn on embeddings for semantic search and RAG | `true` |
| `EMERGENCY_NUMBER` | Number the AI advises calling | `112` |
| `SECRET_KEY` | Session signing key (auto-generated if empty) | — |
| `CHROMA_DIR` | Override the database location | `data/chroma` |

Never commit `.env`. It is listed in `.gitignore`.

## Project structure

```
ai_home_healthcare/
├── run.py                      # starts uvicorn
├── requirements.txt
├── .env.example
├── app/
│   ├── main.py                 # FastAPI app, middleware, error handlers, startup
│   ├── config.py               # settings from .env
│   ├── db.py                   # ChromaDB store + semantic patient index
│   ├── security.py             # bcrypt, sessions, auth dependencies
│   ├── templating.py           # Jinja2 + inline SVG icons
│   ├── routers/
│   │   ├── pages.py            # HTML pages
│   │   ├── api_auth.py         # login, signup, profile, password
│   │   ├── api_patients.py     # patients CRUD, search, import
│   │   ├── api_data.py         # vitals, dashboard, analytics, exports, reports, admin
│   │   └── api_ai.py           # care plans, AI tools, RAG chat, knowledge base, voice
│   ├── services/
│   │   ├── ml_engine.py        # risk score, anomalies, trends, health score
│   │   ├── ai.py               # Groq LLM features
│   │   ├── rag.py              # knowledge base chunking, embedding, retrieval
│   │   ├── repo.py             # scoped data access
│   │   ├── data_io.py          # Excel/CSV import/export, legacy migration
│   │   └── reports.py          # PDF reports
│   ├── knowledge/              # built-in clinical guides (Markdown, seeded into RAG)
│   ├── templates/              # Jinja2 pages
│   └── static/{css,js,vendor}  # design system, page scripts, Chart.js
├── data/                       # chroma/ database + legacy v1 Excel files
├── docs/                       # User guide PDF
├── scripts/                    # build_docs.py
└── legacy_streamlit/           # original v1 Streamlit app (reference only)
```

## Risk model

`risk = 100 × (0.65 × worst-vital severity + 0.35 × weighted mean severity)`. Each vital's severity runs from 0 (in range) to 1 (critical deviation). Scores below 30 are Low, below 60 Moderate, and 60 or above High. The full table is in the user guide.

> HealthGuard AI provides decision support only. It is not a medical device and does not replace professional judgement.
