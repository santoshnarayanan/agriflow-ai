# Contributing to AGRIFLOW-AI

Thank you for looking at this project. It is a learning project for the Claude Certified Architect exams, so clear, small changes are easiest to review.

## Before you start

- Read the [README](README.md) for setup and the [architecture notes](docs/architecture.md) for how the code is laid out.
- [`CLAUDE.md`](CLAUDE.md) lists the rules for using Claude in this project, including the model, the cost limits and the logging rule.
- Open an issue first for anything larger than a small fix, so we can agree on the approach.

## Setting up

Follow the Quick start in the [README](README.md). You need Python 3.11 or later, Podman for the PostgreSQL database, and an Anthropic API key for live calls. Keep the key in a local `.env` file. Never commit it.

## Checks before a pull request

Run these from the project root. None of them calls Claude, so they cost nothing:

```bash
pytest
ruff check .
```

If you changed the frontend, also run:

```bash
cd frontend
npm run build
```

Tests run in mock mode (`AGRIFLOW_MOCK_CLAUDE=true`). A change that affects a Claude prompt, a model setting or the batch also needs the evaluation gate, as described in [Phase 9 of the phases document](docs/phases.md). Include the result in the pull request.

## Making a change

1. Branch from `main`. Use a short name such as `feature/short-description` or `fix/short-description`.
2. Keep each pull request to one change. Put database schema changes in an Alembic migration (`python -m alembic revision --autogenerate -m "message"`) and check the migration both ways.
3. Keep the layers separate: repositories handle database access, services hold the logic, and routes stay thin. Only `agriflow.claude.client` calls Anthropic.
4. Update the docs that describe what you changed: [`docs/phases.md`](docs/phases.md) and [`docs/architecture.md`](docs/architecture.md) for a phase, and the status table in the README.
5. Write a commit message that says what changed and why, in the imperative mood ("Add batch answers table", not "Added").

## Never commit

- `.env` or any file with an API key, token or password
- Real farm data, personal information, or third-party documents
- Generated output such as `batch_runs/`, `evals/results/`, `.venv/` or `frontend/node_modules/`

## Reporting a security problem

Do not open a public issue for a security problem. See [SECURITY.md](SECURITY.md).

## License

By contributing, you agree that your contribution is released under the [MIT license](LICENSE).
