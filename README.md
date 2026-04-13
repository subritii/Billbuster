# 🔍 BillBuster

> An agentic AI system that monitors, decodes, and fights back against the subscription economy — powered by multi-agent orchestration, Plaid, and Gmail.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Environment Variables](#environment-variables)
- [Running the Project](#running-the-project)
- [Agent Reference](#agent-reference)
- [API Endpoints](#api-endpoints)
- [Project Structure](#project-structure)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

BillBuster is a multi-agent AI backend that connects to your bank account (via Plaid) and Gmail to automatically detect, decode, track, and dispute subscriptions. It surfaces hidden recurring charges, alerts you before trials convert, detects price hikes down to the cent, and drafts legally-grounded refund emails on your behalf.

The system is built around **5 specialized AI agents** that communicate through a central orchestrator via an event-driven message bus.

---

## Features

- **Ghost Plan Detector** — Decodes cryptic merchant strings (e.g. `BODi*` → `Beachbody`) using LLM classification
- **Subscription Registry** — Auto-categorizes Digital Services vs. Physical Continuity Plans
- **7-Day Horizon View** — Pre-billing timeline with countdowns and progress bars
- **Kill Switch Window** — Color-coded status (Green / Yellow / Red) for safe cancellation windows
- **Price Hike Guardian** — Flags any billing increase ≥ $0.01 with annual impact summary
- **Trial Auto-Reject** — 24-hour alerts before free trials convert to paid plans
- **Refund Recoup Engine** — RAG-powered dispute drafting with ToS scraping and evidence collection
- **One-Tap Cancel** — Resolves vendor cancellation URLs without requiring manual logins
- **Follow-up Tracker** — Monitors inbox for vendor replies and escalates to chargeback if ignored
- **Unified Notification System** — Push, email, and in-app alerts with user-controlled preferences

---

## Architecture

The system uses an **event-driven multi-agent architecture** with a central Orchestrator routing typed events between 5 specialized agents.

```
Data Sources (Gmail + Plaid)
        │
        ▼
┌─────────────────────┐
│   Ingestion Agent   │  Normalizes raw transactions + emails
└─────────┬───────────┘
          │  TRANSACTIONS_INGESTED
          ▼
┌─────────────────────────────────────────────────────┐
│                    Orchestrator                     │
│         Event Bus · State Store · Agent Router      │
└────┬──────────────┬─────────────────┬───────────────┘
     │              │                 │
     ▼              ▼                 ▼
┌─────────┐  ┌───────────┐  ┌─────────────────┐
│  Ghost  │  │ Guardian  │  │  Refund Recoup  │
│  Plan   │  │   Agent   │  │     Agent       │
│Detector │  │           │  │                 │
└─────────┘  └───────────┘  └─────────────────┘
     │              │                 │
     └──────────────┴────────┬────────┘
                             ▼
                  ┌─────────────────────┐
                  │  Notification Agent │
                  └─────────────────────┘
                             │
                  ┌──────────┼──────────┐
                  ▼          ▼          ▼
             Dashboard   Cancel     Refund
               UI        Portal     Emails
```

### Event Types

| Event | Produced By | Consumed By |
|-----------------------------|---|---|
| `TRANSACTIONS_INGESTED`     | Ingestion Agent     | Orchestrator |
| `SUBSCRIPTION_CLASSIFIED`   | Ghost Plan Detector | Orchestrator |
| `PRICE_HIKE_DETECTED`       | Guardian Agent      | Notification Agent |
| `KILL_SWITCH_STATUS_UPDATE` | Guardian Agent      | Orchestrator |
| `TRIAL_EXPIRING`            | Guardian Agent      | Notification Agent |
| `DISPUTE_INITIATED`         | User Action         | Refund Recoup Agent |
| `DISPUTE_DRAFT_READY`       | Refund Recoup Agent | Notification Agent |
| `ALERT_DISPATCHED`          | Notification Agent  | — |

---

## Tech Stack

| Layer | Technology |
|----------------------|----------------------------|
| Agent orchestration | [LangGraph](https://github.com/langchain-ai/langgraph) |
| LLM | [Anthropic Claude API](https://docs.anthropic.com) |
| Event bus | Redis Streams |
| Database | PostgreSQL + pgvector |
| Bank data | [Plaid API](https://plaid.com/docs/) |
| Email data | Gmail API (OAuth 2.0) |
| RAG retrieval | pgvector + SQLAlchemy |
| ToS scraping | Playwright + BeautifulSoup4 |
| Push notifications | Firebase Cloud Messaging |
| API layer | FastAPI + Uvicorn |
| Language | Python 3.11+ |
| Package manager | uv |
| Infrastructure | Docker + Docker Compose |

---

## Prerequisites

Before you begin, ensure you have the following installed:

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) — `pip install uv`
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- Node.js 18+ (optional, for frontend)

You will also need API credentials for:

- [Anthropic](https://console.anthropic.com/) — Claude API key
- [Plaid](https://dashboard.plaid.com/) — Client ID + Secret (Sandbox to start)
- [Google Cloud Console](https://console.cloud.google.com/) — OAuth 2.0 credentials with Gmail API enabled
- [Firebase](https://console.firebase.google.com/) — Project + service account key (for push notifications)

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/billbuster.git
cd billbuster
```

### 2. Create and activate a virtual environment

```bash
uv venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
uv add langgraph anthropic plaid-python google-auth \
        google-api-python-client redis sqlalchemy \
        asyncpg psycopg2-binary pydantic python-dotenv \
        playwright beautifulsoup4 fastapi uvicorn \
        firebase-admin pgvector alembic
```

Or if a `pyproject.toml` is present:

```bash
uv sync
```

### 4. Install Playwright browsers

```bash
playwright install chromium
```

### 5. Start local infrastructure

```bash
docker compose up -d
```

This starts PostgreSQL (with pgvector) on port `5432` and Redis on port `6379`.

### 6. Run database migrations

```bash
alembic upgrade head
```

---

## Environment Variables

Create a `.env` file in the project root:

```env
# Anthropic
ANTHROPIC_API_KEY=sk-ant-...

# Plaid
PLAID_CLIENT_ID=your_client_id
PLAID_SECRET=your_sandbox_secret
PLAID_ENV=sandbox                   # sandbox | development | production

# Google / Gmail
GOOGLE_CLIENT_ID=your_client_id
GOOGLE_CLIENT_SECRET=your_client_secret
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback

# Database
DATABASE_URL=postgresql://admin:secret@localhost:5432/subscriptions

# Redis
REDIS_URL=redis://localhost:6379/0

# Firebase (push notifications)
FIREBASE_CREDENTIALS_PATH=./firebase-service-account.json

# App
SECRET_KEY=your_jwt_secret_key_here
DEBUG=true
```

> **Never commit `.env` to version control.** It is already listed in `.gitignore`.

---

## Running the Project

### Development mode

```bash
uvicorn app.main:app --reload --port 8000
```

### Run a single agent pipeline manually

```bash
python -m agents.orchestrator.run --user-id test_user_123
```

### Run tests

```bash
pytest tests/ -v
```

### With Docker (full stack)

```bash
docker compose --profile app up
```

---

## Agent Reference

### Ingestion Agent
**Trigger:** Scheduled cron (every 6 hours) or manual sync  
**Inputs:** Plaid access token, Gmail OAuth token  
**Outputs:** Normalized `Transaction[]` and `EmailEvent[]` emitted to bus  
**Key logic:** Deduplication by transaction ID, currency normalization, email receipt parsing

### Ghost Plan Detector
**Trigger:** `TRANSACTIONS_INGESTED` event  
**Inputs:** Raw merchant strings  
**Outputs:** `SUBSCRIPTION_CLASSIFIED` event with decoded brand name, category, cancel URL  
**Key logic:** LLM chain-of-thought decoding + embedding similarity for known merchant patterns

### Guardian Agent
**Trigger:** `SUBSCRIPTION_CLASSIFIED` event + cron (daily)  
**Inputs:** Subscription registry, incoming transactions  
**Outputs:** `PRICE_HIKE_DETECTED`, `TRIAL_EXPIRING`, `KILL_SWITCH_STATUS_UPDATE` events  
**Key logic:** Price delta comparison against baseline, billing date countdowns, Kill Switch window calculation

### Refund Recoup Agent
**Trigger:** `DISPUTE_INITIATED` event  
**Inputs:** Transaction history, vendor ToS, Gmail receipt history  
**Outputs:** `DISPUTE_DRAFT_READY` event with email draft  
**Key logic:** RAG retrieval over transaction history + ToS scraping + structured dispute prompt

### Notification Agent
**Trigger:** Any alert-type event  
**Inputs:** Event payload + user notification preferences  
**Outputs:** Push notification, in-app alert, or email  
**Key logic:** Channel routing, quiet hours enforcement, deduplication of repeat alerts

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/plaid/link` | Generate Plaid Link token |
| `POST` | `/auth/plaid/exchange` | Exchange public token for access token |
| `GET` | `/auth/gmail` | Initiate Gmail OAuth flow |
| `GET` | `/subscriptions` | List all detected subscriptions |
| `GET` | `/subscriptions/:id` | Get single subscription details |
| `GET` | `/dashboard/horizon` | 7-day billing timeline |
| `POST` | `/disputes/initiate` | Trigger Refund Recoup Agent |
| `GET` | `/disputes/:id` | Get dispute status and draft |
| `POST` | `/disputes/:id/send` | Send dispute email via Gmail |
| `GET` | `/alerts` | Get all active notifications |
| `PATCH` | `/alerts/preferences` | Update notification preferences |

Full API docs available at `http://localhost:8000/docs` (Swagger UI) when running in development mode.

---

## Project Structure

```
billbuster/
├── agents/
│   ├── ingestion/
│   │   ├── agent.py
│   │   ├── plaid_client.py
│   │   └── gmail_client.py
│   ├── ghost_detector/
│   │   ├── agent.py
│   │   └── prompts.py
│   ├── guardian/
│   │   ├── agent.py
│   │   ├── price_monitor.py
│   │   └── kill_switch.py
│   ├── refund_recoup/
│   │   ├── agent.py
│   │   ├── tos_scraper.py
│   │   ├── evidence_collector.py
│   │   └── draft_templates.py
│   └── notification/
│       ├── agent.py
│       └── channels.py
├── orchestrator/
│   ├── graph.py               # LangGraph state graph definition
│   ├── router.py              # Event routing logic
│   └── run.py                 # Entry point
├── shared/
│   ├── models.py              # Pydantic data models
│   ├── events.py              # Event type definitions
│   └── bus.py                 # Redis Streams client
├── db/
│   ├── schema.py              # SQLAlchemy models
│   └── migrations/            # Alembic migration files
├── app/
│   ├── main.py                # FastAPI app
│   ├── routers/               # API route handlers
│   └── middleware/            # Auth, logging
├── tests/
│   ├── agents/
│   └── integration/
├── docker-compose.yml
├── pyproject.toml
├── .env.example
└── README.md
```

---

## Roadmap

- [x] Multi-agent architecture design
- [x] Shared event bus and data models
- [ ] Ingestion Agent — Plaid integration
- [ ] Ingestion Agent — Gmail integration
- [ ] Ghost Plan Detector — LLM merchant decoder
- [ ] Guardian Agent — price hike detection
- [ ] Guardian Agent — Kill Switch Window logic
- [ ] Orchestrator — LangGraph wiring
- [ ] Refund Recoup Agent — ToS scraper
- [ ] Refund Recoup Agent — dispute email drafting
- [ ] Notification Agent — push + email channels
- [ ] FastAPI layer
- [ ] Frontend dashboard (Next.js)
- [ ] One-tap cancel portal
- [ ] Follow-up tracker + chargeback escalation
- [ ] User authentication (JWT)
- [ ] Production deployment (Railway / Render / AWS)

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/agent-name`
3. Commit your changes: `git commit -m 'feat: add guardian price hike logic'`
4. Push to the branch: `git push origin feature/agent-name`
5. Open a Pull Request

Please follow [Conventional Commits](https://www.conventionalcommits.org/) for commit messages.

---

## License

This project is licensed under the MIT License. See [LICENSE](./LICENSE) for details.

---

<p align="center">Built to fight the subscription economy — one charge at a time.</p>
