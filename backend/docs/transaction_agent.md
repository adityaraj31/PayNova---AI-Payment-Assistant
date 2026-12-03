# Transaction Agent

Read-only PayNova agent for natural-language transaction history, search,
aggregations, grouping, comparisons, and status lookups.

## Architecture

```
User Query → POST /api/v1/chat
          → ChatService (injects X-User-Id)
          → Orchestrator.handle
          → TransactionAgent
          → LLM tool calling
          → Typed tools → TransactionService → TransactionRepository
          → Structured ChatResponse
```

## Auth

All chat and transaction endpoints require the gateway header:

```
X-User-Id: user_demo_001
X-Timezone: Asia/Kolkata   # optional
```

LLM output never supplies `user_id`.

## Tools

| Tool | Purpose |
|------|---------|
| `search_transactions` | Filtered list + sort + pagination |
| `get_transaction_details` | Single transaction |
| `get_transaction_status` | Status lookup |
| `aggregate_transactions` | sum / avg / count / min / max |
| `group_transactions` | day/week/month/merchant/category/... |
| `compare_transactions` | Two period comparison |
| `resolve_counterparty` | Ambiguous name/UPI resolution |

## Example chat request

```bash
curl -s http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -H 'X-User-Id: user_demo_001' \
  -d '{
    "messages": [{"role":"user","content":"How much did I spend on groceries last month?"}],
    "timezone": "Asia/Kolkata"
  }'
```

### Example response shape

```json
{
  "reply": "You spent ₹1,200.00 on groceries last month across 1 payment.",
  "session_id": "...",
  "agent": "transaction_agent",
  "data": {
    "transactions": [],
    "summary": {
      "metrics": {"sum": "1200.00", "count": 1},
      "currency": "INR",
      "applied_filters": {"direction": "outgoing", "category": "groceries"},
      "sample_transaction_ids": ["..."]
    },
    "groups": null,
    "comparison": null,
    "applied_filters": {"direction": "outgoing", "category": "groceries"},
    "date_range": {"from": "...", "to": "..."},
    "transaction_references": ["..."],
    "pagination": null,
    "clarification": null,
    "chart_hint": "none"
  },
  "error": null,
  "handoff": null
}
```

## Direct transaction APIs

```bash
# List
curl -H 'X-User-Id: user_demo_001' \
  'http://localhost:8000/api/v1/transactions?direction=outgoing&limit=10'

# Aggregate
curl -X POST -H 'X-User-Id: user_demo_001' -H 'Content-Type: application/json' \
  http://localhost:8000/api/v1/transactions/aggregate \
  -d '{"filters":{"direction":"outgoing","category":"food"},"metrics":["sum","count"]}'
```

## Financial rules

- Spending totals use **successful outgoing** payments only (failed/pending/reversed excluded).
- Received totals include **successful/refunded incoming** payments.
- Amounts are computed in `TransactionService`, never by the LLM.
- UPI IDs are masked in API/agent payloads.

## Demo users

| User ID | Purpose |
|---------|---------|
| `user_demo_001` | Primary seeded wallet |
| `user_demo_002` | Isolation test wallet |

## Testing

```bash
cd backend
uv sync
uv run pytest -q
```
