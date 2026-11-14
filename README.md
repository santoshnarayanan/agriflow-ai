# AGRIFLOW-AI

An AI-powered agricultural intelligence platform, built as a hands-on project for the Claude Certified Architect (CCA) exams.

See `CLAUDE.md` for the project rules and phase plan. Background material is in `project-knowledge/`.

## Quick start (Windows)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env   # then put your key in .env
```

Start the database (Podman):

```bash
podman compose up -d db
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
