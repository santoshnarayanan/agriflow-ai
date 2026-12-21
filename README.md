# AGRIFLOW-AI

An AI-powered agricultural intelligence platform, built as a hands-on project for the Claude Certified Architect (CCA) exams.

## Project status

| # | Phase | Status |
|---|---|---|
| 1 | Scaffold and first Claude call | Done |
| 2 | Database and domain (Farm, Field, Crop) | Done |
| 3 | Repository and service layer | Done |
| 4 | API | Done |
| 5 | Chat with streaming and minimal UI | Done |
| 6 | Structured output and tools | Done |
| 7 | Vision and PDFs | Done |
| 8 | RAG with citations | Done |
| 9 | Cost, caching and evals | Done |
| 9.5 | Batch answers in the database | Done |
| 11 | MCP server (read-only farm data for Claude Desktop) | Done |
| 10 | Time-series data and forecasting | Done (simulated data) |
| 12–22 | Multi-agent, feedback, guardrails, observability, open-source and vision models, full UI, deployment, events, workflows, gateway | Planned, see [docs/phases.md](docs/phases.md) |

## Documentation

- [`docs/architecture.md`](docs/architecture.md): how the system is built, with diagrams. Start here.
- [`docs/phases.md`](docs/phases.md): what each phase set out to do, what was built, and how it was checked.
- [`CLAUDE.md`](CLAUDE.md): rules for Claude Code when it works on this project.

Background material is in `project-knowledge/`.

## Quick start (Windows)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env   # then put your key in .env
```

Start the database (Podman, PostgreSQL 18 with TimescaleDB and pgvector, on port 5433). The image is the TimescaleDB one, and its data directory is `/home/postgres/pgdata/data`:

```bash
podman volume create agriflow-pgdata
podman run -d --name agriflow-db -e POSTGRES_USER=agriflow -e POSTGRES_PASSWORD=agriflow -e POSTGRES_DB=agriflow -p 5433:5432 -v agriflow-pgdata:/home/postgres/pgdata/data docker.io/timescale/timescaledb-ha:pg18
```

Create the test database once, and enable the vector and TimescaleDB extensions in the main database (the migration also enables TimescaleDB, so this is a check):

```bash
podman exec agriflow-db psql -U agriflow -d agriflow -c "CREATE DATABASE agriflow_test;"
podman exec agriflow-db psql -U agriflow -d agriflow -c "CREATE EXTENSION IF NOT EXISTS vector;"
podman exec agriflow-db psql -U agriflow -d agriflow -c "CREATE EXTENSION IF NOT EXISTS timescaledb;"
podman exec agriflow-db psql -U agriflow -d agriflow_test -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

Apply the database migrations:

```bash
python -m alembic upgrade head
```

Keys go in `.env` (copy `.env.example` first): `ANTHROPIC_API_KEY` for Claude and `VOYAGE_API_KEY` for embeddings. Keep both out of Git.

First Claude call (costs a fraction of a rupee on Haiku):

```bash
python scripts/hello_claude.py
```

Run the API and the chat screen in two terminals. Both start from the folder shown.

**Terminal 1: the API.** Run from the project root, the folder that contains `pyproject.toml` (not the `frontend` folder), with the virtual environment active:

```bash
cd C:\Projects\langchain\agriflow-ai
.venv\Scripts\activate
python -m uvicorn agriflow.api.main:app --reload
```

**Terminal 2: the screens.** Run from the `frontend` folder inside the project:

```bash
cd C:\Projects\langchain\agriflow-ai\frontend
npm install
npm run dev
```

Then open http://127.0.0.1:5173 in a browser. Set `AGRIFLOW_MOCK_CLAUDE=true` in `.env` to test without spending credits.

Tests (no network, no credits):

```bash
pytest
```

### Try the knowledge base (Phase 8)

With the API running, open http://127.0.0.1:8000/docs:

1. `POST /knowledge/documents`: upload a text-based PDF (not a scan), with a title. Scanned PDFs are refused with a clear message.
2. `GET /knowledge/documents`: check the document and its page count.
3. `POST /knowledge/ask`: ask a question the document covers, then one it does not. The first should cite a page; the second should say the knowledge base does not contain it.

Live questions use the Voyage free allowance and a small amount of Claude usage.

## Example questions to try

Use these after you've added a farm, a field and a crop, and uploaded a document. Each one says what a good answer looks like.

**Chat screen**
- "What should I check in my wheat field before the next irrigation?" A good answer is general, names the field's crop if you've added one, and recommends confirming with a local expert.
- Follow up with "Which of those matters most in winter?" A good answer refers back to the first answer, which shows the conversation is remembered.

**Assistant screen (with a farm selected)**
- "How many hectares do I have on this farm?" A good answer lists each field's area from the database.
- "What crops are on my fields?" A good answer lists the crops for each field, with sowing dates where they exist.
- "What should I do before applying fertilizer to wheat?" A good answer cites the knowledge base by document and page, once the wheat guide is uploaded.

**Soil report screen (upload a typed PDF)**
- "What is the soil pH, and does the report recommend any action for it?" A good answer quotes the pH values and says whether the report gives an action.
- "What is the rainfall forecast for next month?" A good answer says the report doesn't cover it. It should not guess.

**Photo check screen**
- Upload a clear photo of a crop problem. A good answer describes what is visible, lists possible causes with a confidence level, and says when an expert should look.

## Layout

| Path | Purpose |
|---|---|
| `src/agriflow/config.py` | Settings and model IDs |
| `src/agriflow/claude/` | The only Anthropic SDK integration |
| `src/agriflow/domain`, `repositories`, `services`, `api` | Added phase by phase |
| `.claude/skills/` | Reusable Claude Code skills for this project |
| `CLAUDE.md` | Instructions for Claude Code |

## Security

`.env` holds the Anthropic API key and is git-ignored. Never commit it or paste it into chat.

## Disclaimer

AGRIFLOW-AI is a learning and research project. Its recommendations, photo checks, soil report answers and forecasts are drafts for a qualified agronomist to review. Do not rely on them alone for decisions about crops, soil, irrigation or pest control. Much of the data in the project is simulated, and the app labels it as such.

## License

MIT. See [LICENSE](LICENSE).
