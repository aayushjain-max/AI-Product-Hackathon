# Nexus AI CRM — Intelligent Enterprise Sales Platform

Nexus CRM is an enterprise-grade AI Sales Intelligence CRM featuring automated audio call transcription and extraction, explainable multi-signal lead scoring, 7-stage pipeline management, adaptive sales rep learning, multi-tenant security isolation, and scheduled background automations.

---

## Key Features

- **Audio Call Intelligence & Speech-to-Text**: Upload audio call recordings (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.webm`) or transcripts for automatic conversation intelligence, sentiment classification, objection tracking, action items, and executive summaries.
- **Explainable Lead Scoring**: Dynamic 0–100 lead score calculation based on company size, deal value, engagement frequency, meeting velocity, and buying signals, with transparent mode logging (`LLM` vs `Rule-Based Fallback`).
- **Next Best Action & AI Drafts**: Generates personalized email follow-ups and next milestone recommendations matching rep style preferences (direct, consultative, formal).
- **7-Stage Interactive Pipeline**: Visual drag-and-drop / stage transition tracking across Lead, Contacted, Qualified, Proposal, Negotiation, Won, and Lost.
- **Manager & Team Intelligence**: Team-wide KPI tracking, rep follow-up compliance rates, stale lead breakdown with root cause diagnostics, and performance analytics.
- **Slack & Microsoft Teams Daily Digest**: Automated morning dispatch of priority deals, overdue follow-ups, and action items.
- **Enterprise Security & Data Isolation**:
  - JWT Authentication & Role-Based Access Control (RBAC).
  - Multi-tenant tenant boundary checks across all queries (`organization_id`).
  - Cryptographic token encryption (AES-Fernet) for OAuth credentials at rest.
  - Strict upload MIME type and file extension whitelist validation.
  - Security headers enforced (CSP, X-Frame-Options: DENY, nosniff, strict-origin).

---

## Project Structure

```
crm-app/
├── backend/
│   ├── app/
│   │   ├── ai/              # AI Intelligence modules (scoring, call analysis, stale engine)
│   │   ├── integrations/    # Email (Gmail/Outlook), Digest (Slack/Teams), Calendar
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── routes/          # FastAPI API route controllers
│   │   ├── schemas/         # Pydantic request/response schemas
│   │   ├── services/        # Business logic & authentication services
│   │   └── tasks/           # Background scheduler & call processing pipeline
│   ├── crm.db               # SQLite database
│   ├── requirements.txt     # Python dependencies
│   └── test_*.py            # Automated test suites
├── frontend/
│   ├── src/
│   │   ├── components/      # React UI views, modals, and navigation
│   │   ├── services/        # Typed API clients
│   │   ├── types/           # CRM domain TypeScript definitions
│   │   └── App.tsx          # Main application shell
│   ├── package.json         # Frontend dependencies (React, Vite, TailwindCSS)
│   └── vite.config.ts       # Vite build configuration
└── START_CRM.bat            # One-click launcher for Windows
```

---

## Getting Started

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### 2. Backend Setup
```bash
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### 4. Windows One-Click Start
Double-click `START_CRM.bat` in the `crm-app` directory to simultaneously launch the backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`).

---

## Default Test Credentials

| Role | Email | Password |
|------|-------|----------|
| **Admin / Executive** | `alex.mercer@apexcloud.io` | `admin123` |
| **Sales Rep** | `elena.rostova@vanguard.io` | `rep12345` |

---

## Automated Verification & Test Suites

Run the backend verification and security test suites:

```bash
cd backend
# Strix Security Audit & Penetration Tests
python test_security.py

# Intelligence & Pipeline Automation Tests
python test_all_enhancements.py
```
