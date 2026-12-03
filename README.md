# PayNova — AI Payment Assistant

Modular monolith: FastAPI agents in one backend process, React UI on the side.

## Structure

```
paynova/
├── backend/           # Python (uv) — FastAPI modular monolith
│   ├── app/
│   │   ├── agents/
│   │   ├── orchestrator/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── tools/
│   │   ├── integrations/
│   │   ├── workflows/
│   │   └── main.py
│   ├── tests/
│   └── pyproject.toml
├── frontend/          # React + TypeScript (Vite)
├── infrastructure/    # Deploy / IaC
├── evaluations/       # Agent / model evals
├── docker-compose.yml
├── .env.example
└── README.md
```

## Prerequisites

- [uv](https://docs.astral.sh/uv/)
- Node.js 20+
- Docker (optional)

## Quick start

```bash
# Backend
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

- API: http://localhost:8000  
- Docs: http://localhost:8000/docs  
- UI: http://localhost:5173  

Copy `.env.example` → `.env` and fill in secrets before using LLM features.

## Transaction Agent

The backend includes a read-only **Transaction Agent** for natural-language
payment history queries (English / Hindi / Hinglish).

- Docs: `backend/docs/transaction_agent.md`
- Chat API: `POST /api/v1/chat` with header `X-User-Id`
- Evals: `evaluations/transaction_agent_cases.json`

