# Transaction Agent Evaluations

Evaluation cases live in `transaction_agent_cases.json`.

They cover:

- Multilingual (English / Hindi / Hinglish)
- Compound filters
- Follow-up context reuse
- Ambiguous merchants
- Incorrect tool arguments
- API/tool failures
- Financial accuracy (deterministic expected sums)
- Cross-user data isolation
- Handoff to payment/refund/dispute agents

Automated pytest coverage mirrors these cases with a mocked LLM
(`backend/tests/`). Run live LLM evals manually when `OPENAI_API_KEY` is set.
