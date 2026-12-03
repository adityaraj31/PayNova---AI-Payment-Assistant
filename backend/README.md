# PayNova Backend

Modular monolith FastAPI service managed with [uv](https://docs.astral.sh/uv/).

## Setup

```bash
cd backend
uv sync
cp ../.env.example ../.env   # set OPENAI_API_KEY for live chat
```

## Run

```bash
uv run uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

## Transaction Agent

See [docs/transaction_agent.md](docs/transaction_agent.md) for architecture,
tools, auth headers, example requests/responses, and financial rules.

Quick chat example:

```bash
curl -s http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -H 'X-User-Id: user_demo_001' \
  -d '{"messages":[{"role":"user","content":"Show failed transactions above ₹500."}],"timezone":"Asia/Kolkata"}'
```

Demo user `user_demo_001` is seeded on startup with sample INR/UPI transactions.

## Test

```bash
uv run pytest
```

Evaluation cases: `../evaluations/transaction_agent_cases.json`
