# AGRIFLOW-AI - project guide for Claude

AGRIFLOW-AI is an agricultural intelligence platform: farms, fields, crops, soil, weather, irrigation, yield, disease, and AI recommendations. It is also the hands-on practice project for the Claude Certified Architect (CCA) Foundation and Architect exams.

Full vision: `project-knowledge/Project Envison.txt`. Background documents are in `project-knowledge/`.

## Stack
- Python 3.11+ (3.11 is installed locally), FastAPI, SQLAlchemy 2.x, Pydantic v2
- PostgreSQL 18 with TimescaleDB and pgvector in Podman (`compose.yaml`, image `timescale/timescaledb-ha:pg18`)
- Claude via the official `anthropic` Python SDK only. Never use OpenAI-compatible shims.
- Frontend (later phase): React + Vite
- Git hosting: GitHub. Never commit `.env`.

## Commands
- Setup: `python -m venv .venv` then `.venv\Scripts\activate` then `pip install -e ".[dev]"`
- Database: start the Podman container as in `README.md` (PostgreSQL 18 with TimescaleDB and pgvector, port 5433). Enable the `vector` extension in both `agriflow` and `agriflow_test`, and `timescaledb` in `agriflow` (the test suite enables `timescaledb` in `agriflow_test` itself). `podman compose` is not installed.
- Migrations: `python -m alembic upgrade head` (new migration: `python -m alembic revision --autogenerate -m "message"`)
- Tests (no API calls): `pytest`
- Lint: `ruff check .`
- First Claude call: `python scripts/hello_claude.py`
- API (phase 2+): `uvicorn agriflow.api.main:app --reload`
- Frontend (phase 5+): `cd frontend` then `npm install` then `npm run dev`
- MCP server (phase 11+): `python -m agriflow.mcp_server` (stdio, for Claude Desktop; read-only tools in `src/agriflow/mcp_server/`).
- Nightly batch (phase 9+): `python -m agriflow.batch submit`, then later `python -m agriflow.batch collect`. Answers are saved in the `batch_answers` table (phase 9.5); `collect` reads the newest batch id from the table.
- Evaluation gate (phase 9+): `python -m evals --live --gate` before merging a change. It fails if any case in `evals/baseline.json` no longer passes. Update the baseline only with `--update-baseline`, and commit that file.
- Evaluation set (phase 9+): `python -m evals --live` (calls Claude, spends credits); one case: `python -m evals --live --case ID`. Without `--live` it does nothing.
- Knowledge base (phase 8+): API only, with no screen in the React app. Upload a PDF with `POST /knowledge/documents`, then ask with `POST /knowledge/ask`. Both are in the interactive API page at `/docs` (FastAPI's generated page, served by `uvicorn`).
- Readings (phase 10+): `python scripts/seed_readings.py --days 60` loads simulated readings. `python scripts/import_readings.py --kind soil_moisture --file readings.csv` imports real ones; the whole file is checked before anything is stored. Kinds: soil_moisture, soil_temperature, weather, irrigation.
- Assistant code execution (phase 10+): on by default. `AGRIFLOW_CODE_EXECUTION=false` turns it off.

## Claude usage rules (cost and exam discipline)
1. Default model is `claude-haiku-5-5`. Switch the orchestrator to `claude-sonnet-5-5` only when a task needs stronger reasoning. Opus is not used at runtime.
2. Every model call goes through `agriflow.claude.client` so usage and cost get logged. Do not create `Anthropic()` clients elsewhere.
2a. Embeddings (Voyage AI, a separate service from Claude) go only through `agriflow.embeddings.voyage`. Do not create `voyageai.Client` elsewhere. The model used for documents and questions must be the same.
3. Read the model ID and token limits from `agriflow.config`. Do not hardcode model strings in feature code.
4. Tests use mock mode (`AGRIFLOW_MOCK_CLAUDE=true`) and never spend credits.
5. Set `max_tokens` explicitly on every request. Cap output with `AGRIFLOW_MAX_OUTPUT_TOKENS`.
6. Do not send `temperature`, `top_p`, `top_k`, `budget_tokens`, or assistant prefill. They are removed or rejected on current models.
7. Never print, log, or paste the API key. Load it only from the environment.
8. Cache what repeats: instructions, tool lists and documents sent with many questions use `cache_control`. Measure any cost change with the evaluation set (`python -m evals --live`) and keep all cases passing.

## Architecture layers
- `domain/`: pure models (Farm, Field, Crop). No I/O.
- `repositories/`: database access only.
- `services/`: business logic. Calls repositories and Claude.
- `api/`: FastAPI routes. Thin, calls services.
- `claude/`: the only place that talks to Anthropic.
- `agents/` (phases 5 to 10): tool definitions, prompts, and orchestration.

## Documentation (keep current)
- `docs/architecture.md`: the living system design with Mermaid diagrams.
- `docs/phases.md`: one section per phase (goal, built, verified, open items).
- At the end of every phase, update both files and the status table in `README.md`. Do not copy their content into this file; link to them.

## Database address
Use `127.0.0.1`, not `localhost`. On Windows, `localhost` adds about ten seconds per connection. The address is set in `src/agriflow/config.py` (the default), `tests/conftest.py`, and `.env.example`. Keep those three in step.

## Phases
1. Scaffold, config, first Claude call (done)
2. Database and domain: Farm, Field, Crop on Postgres (done, branch `phase-2-domain-db`)
3. Repository and service layer (done)
4. API (done)
5. Chat with streaming and minimal React UI (done)
6. Structured output and tools (done)
7. Vision and PDFs (done)
8. RAG with citations (done)
9. Cost, caching, Batches and evals (done; batch charge confirmed on the Console cost export, 29 November 2026: $0.00016)
9.5. Batch answers in the database (done): nightly batch answers are stored per field, and the Fields screen shows the latest one
10. Time-series data (TimescaleDB) and forecasting (done 6 December 2026, with simulated data; merged to main in PR #15)
11. MCP server (done: read-only tools; run with `python -m agriflow.mcp_server`)
12. Multi-agent orchestrator
13. Feedback and adaptive ranking
14. Guardrails and approvals
15. Observability and cost
16. Open-source models
17. Computer vision model
18. Full React UI with login and security
19. Containers and Kubernetes on Podman
20. Events with Redpanda
21. Durable workflows (Temporal)
22. Platform gateway (GaaS)

The full plan, with Claude features and AI engineering concepts per phase, is in `docs/phases.md`.

## Exam topics mapped to this project
Track the CCA domains here as features are built: prompt engineering, tool design and MCP, context management, reliability and error handling, cost and latency, and multi-agent architecture. The skills in `.claude/skills/` hold the repeatable patterns.
