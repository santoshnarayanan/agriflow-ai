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
| 8 | RAG with citations | In progress |
| 9–22 | Vision, RAG, cost and evals, time-series, MCP, agents, feedback, guardrails, UI, deployment, events | Planned, see [docs/phases.md](docs/phases.md) |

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

Start the database (Podman, PostgreSQL 18 on port 5433):

```bash
podman volume create agriflow-pgdata
podman run -d --name agriflow-db -e POSTGRES_USER=agriflow -e POSTGRES_PASSWORD=agriflow -e POSTGRES_DB=agriflow -p 5433:5432 -v agriflow-pgdata:/var/lib/postgresql docker.io/library/postgres:18
```

Create the test database once:

```bash
podman exec agriflow-db psql -U agriflow -d agriflow -c "CREATE DATABASE agriflow_test;"
```

Apply the database migrations:

```bash
python -m alembic upgrade head
```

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

Then open http://127.0.0.1:5173 in a browser.
```

Open http://127.0.0.1:5173 in a browser. Set `AGRIFLOW_MOCK_CLAUDE=true` in `.env` to test without spending credits.

Tests (no network, no credits):

```bash
pytest
```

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
