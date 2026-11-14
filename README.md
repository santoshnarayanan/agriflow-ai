# AGRIFLOW-AI

An AI-powered agricultural intelligence platform, built as a hands-on project for the Claude Certified Architect (CCA) exams.

## Project status

| # | Phase | Status |
|---|---|---|
| 1 | Scaffold and first Claude call | Done |
| 2 | Database and domain (Farm, Field, Crop) | Done |
| 3 | Repository and service layer | Done |
| 4 | API | In progress |
| 5–11 | Chat, tools, vision, caching, MCP, agents, React UI | Planned |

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
