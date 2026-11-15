# AGRIFLOW-AI Phases

> One section per phase: what it aimed to do, what was built, and how it was checked.
> Status: **Done**, **In progress**, or **Planned**.

## 1. Roadmap

```mermaid
flowchart LR
    p1[1 Scaffold<br/>and first call] --> p2[2 Database<br/>and domain]
    p2 --> p3[3 Repository<br/>and service]
    p3 --> p4[4 API]
    p4 --> p5[5 Chat with<br/>streaming]
    p5 --> p6[6 Structured output<br/>and tools]
    p6 --> p7[7 Vision<br/>and PDFs]
    p7 --> p8[8 Caching<br/>and batches]
    p8 --> p9[9 MCP server]
    p9 --> p10[10 Multi-agent<br/>orchestrator]
    p10 --> p11[11 React UI<br/>and security]

    classDef done fill:#c8e6c9,stroke:#2e7d32,color:#000
    classDef wip fill:#fff9c4,stroke:#f9a825,color:#000
    classDef planned fill:#f5f5f5,stroke:#9e9e9e,stroke-dasharray:5 5,color:#555
    class p1,p2 done
    class p3 done
    class p4 done
    class p5 done
    class p6 wip
    class p7,p8,p9,p10,p11 planned
```

## 2. Summary

| # | Phase | Goal | Status | Branch |
|---|---|---|---|---|
| 1 | Scaffold | Project structure, config, first Claude call | Done | `main` |
| 2 | Database and domain | Farm, Field, Crop stored in PostgreSQL | Done | `phase-2-domain-db` |
| 3 | Repository and service | Clean data access and business rules | Done | `feature/phase-3-repo-service` |
| 4 | API | FastAPI routes for farms, fields, crops | Done | `feature/phase-4-api` |
| 5 | Chat with streaming and minimal UI | Agronomist assistant that answers as it types, with a first React screen | Done | `feature/phase-5-chat` |
| 6 | Structured output and tools | Typed recommendations, and an assistant that looks up farm data with tools | In progress | `feature/phase-6-tools` |
| 7 | Vision and PDFs | Diagnose disease photos, read soil reports | Planned | |
| 8 | Caching and batches | Lower cost for repeated and bulk calls | Planned | |
| 9 | MCP server | Expose farm data to Claude Desktop | Planned | |
| 10 | Multi-agent orchestrator | Soil, weather and disease agents under one coordinator | Planned | |
| 11 | React UI and security | Login, dashboards, secure cookies | Planned | |

---

## Phase 1: Scaffold and first call

**Goal:** set up the project so every later phase has a clean base, and prove the Claude connection works.

**Built**
- Python package layout under `src/agriflow/`
- `config.py`: all settings and model IDs in one place
- `claude/client.py`: the single Anthropic client, with usage and cost logging
- `claude/mock.py`: offline responses for tests
- `scripts/hello_claude.py`: one Haiku 5.5 call that prints the answer and cost
- `CLAUDE.md`, two project skills, `README.md`, `.gitignore`, `.env.example`
- Three offline tests

**How it was checked**
- Tests pass with no network.
- `hello_claude.py` returned an answer from `claude-haiku-5-5` with `stop_reason: end_turn`.

**Open items:** none.

---

## Phase 2: Database and domain

**Goal:** store Farm, Field and Crop in PostgreSQL 18 with rules that protect the data.

**Built**
- `domain/`: Farm, Field and Crop as Pydantic models
  - Field area must be greater than zero
  - Crop harvest can't come before sowing
- `db/`: SQLAlchemy tables, base class with naming rules, session factory
- `migrations/`: Alembic setup and the first migration `create farms fields crops`
- PostgreSQL 18 in Podman on port **5433**, so it doesn't clash with the native install on 5432
- Test database `agriflow_test` on the same Podman server

**How it was checked**
- 13 tests pass in total: 6 domain tests (offline), 4 database tests (against Podman), and 3 Claude client tests from Phase 1
- Migration applied to the development database; the three tables exist
- Deleting a farm removes its fields and crops (verified by a test)
- Ruff lint is clean

**Decisions made**
- Database connection uses `127.0.0.1`, not `localhost`. On Windows, `localhost` added about ten seconds per connection.
- Tests use a separate database so they never touch development data.

**Open items**
- The Phase 2 doc and architecture doc were written after the code was committed.
- `.env.example` and `config.py` both hold the database address. Keep them in step.

---

## Phase 3: Repository and service layer

**Goal:** separate data access from business rules, so the API and Claude features both use the same logic.

**Built**
- `repositories/`: `FarmRepository`, `FieldRepository`, `CropRepository`. They are the only code that runs queries, and they return domain models, never ORM rows.
- `services/`: `FarmService`, `FieldService`, `CropService`, holding the business rules:
  - a field must belong to an existing farm
  - a crop must be planted in an existing field
  - harvest can't come before sowing
  - area must stay above zero when a field is updated
  - missing items raise `NotFoundError`; broken rules raise `BusinessRuleError`
- `services/errors.py`: the two error types the API will map to HTTP codes in Phase 4

**How it was checked**
- 27 tests pass in total:
  - 10 service tests use in-memory fake repositories, so they run with no database
  - 4 repository tests run against the Podman test database
  - 13 tests from Phases 1 and 2 still pass
- Ruff lint is clean

**Decisions made**
- Services raise domain errors, not HTTP errors. This keeps the business layer free of web code.
- The Claude layer will sit beside the services and will not run SQL.

**Open items**
- No API yet. Phase 4 adds the routes.

---

## Phase 4: API

**Goal:** expose farm data over HTTP.

**Built**
- `api/main.py`: the FastAPI app. Maps `NotFoundError` to 404 and `BusinessRuleError` to 422. Adds `GET /health`.
- `api/routes/`: farms, fields and crops, under the paths below
- `api/schemas.py`: request bodies that reject unknown fields and invalid values
- `api/deps.py`: one database session per request, and the services built from it

| Method | Path | Result |
|---|---|---|
| POST | `/farms` | 201 created |
| GET | `/farms` | list |
| GET, PUT, DELETE | `/farms/{id}` | read, rename, delete (204) |
| POST, GET | `/farms/{id}/fields` | create (201), list |
| GET, PUT, DELETE | `/fields/{id}` | read, update, delete (204) |
| POST, GET | `/fields/{id}/crops` | plant (201), list |
| GET, DELETE | `/crops/{id}` | read, remove (204) |
| GET | `/health` | status and version |

**How it was checked**
- 35 tests pass in total. The 8 API tests use FastAPI's test client against the Podman test database. They cover CRUD, 404 for missing items, 422 for invalid input and broken rules, and unknown fields being rejected.
- Ruff lint is clean.
- Service tests now expect `BusinessRuleError` for an invalid field update, so the API returns 422 rather than a server error.

**Open items**
- Start the server yourself to check the interactive docs: `python -m uvicorn agriflow.api.main:app --reload`, then open http://127.0.0.1:8000/docs.
- No authentication yet. It arrives with the React UI in Phase 11.

---

## Phase 5: Chat with streaming and minimal UI

**Goal:** an agronomist assistant that streams its answer as it's written, with a first screen to try it in. Login and the full security work stay in Phase 11.

**Built**
- Backend first:
  - `claude/client.py`: `stream_reply()` streams text from Claude. If the API is unreachable, the user sees a safe message and the detail is logged.
  - `services/chat_service.py`: adds the agronomist rules to the prompt, adds the chosen farm's fields and crops as context, and sends only the last 10 turns.
  - `POST /chat/stream`: takes the conversation so far, validates it, and streams back plain text. The server keeps no chat history.
- Then the UI, in `frontend/`:
  - Vite, React and TypeScript
  - a farm picker, a chat window that streams the reply, Stop and Clear buttons
  - replies shown as plain text, so they can't run as code
  - a Vite proxy, so the browser talks only to the local backend

**Rules applied**
- The default model is Haiku 5.5, and each reply is capped at `AGRIFLOW_MAX_OUTPUT_TOKENS`.
- The API key is read only by the backend. The browser never sees it.
- Mock mode is on for all tests, so testing costs nothing.

**How it was checked**
- 45 tests pass in total. 10 are new chat tests, which run in mock mode. They cover the streamed reply, farm context, 404 for an unknown farm, 422 for a conversation that doesn't end with a user message, empty or oversized messages, too many messages, trimming of the history, and the safe message when Claude is unreachable.
- Ruff lint is clean.
- The UI passes the TypeScript check and the production build.

**Open items**
- Real replies need a live run: set `AGRIFLOW_MOCK_CLAUDE=false`, then start the backend and `npm run dev`. A short chat costs a fraction of a rupee.
- Login, cookies and CSRF protection arrive in Phase 11.
- Prompt caching for the long agronomist rules is planned for Phase 8.

---

## Phase 6: Structured output and tools

**Goal:** Claude returns validated data, and an assistant can call our functions to look up facts instead of guessing.

**Built**
- **Structured output:** `POST /fields/{id}/recommendation` returns a `FieldRecommendation` (summary, urgency, actions, confidence, data gaps). Claude's reply is checked against the model before it reaches the caller.
- **Tools:** four read-only tools for the assistant: `list_farms`, `get_farm`, `list_fields`, `list_crops`. Each has a strict schema, and every call is validated before it runs.
- **Bounded loop:** `POST /agent/ask` runs the tool loop by hand. It stops when Claude answers, on refusal or a length limit, or after `AGRIFLOW_MAX_TOOL_ROUNDS` (default 5).
- Tool failures go back to Claude as error results, so the loop never crashes on bad input.

**Changed from the original plan:** soil, weather and alert tools need tables that don't exist yet. They are added in the phase that builds those tables. Phase 6 uses only the farm data we already store.

**How it was checked**
- 58 tests pass in total. 13 are new and run in mock mode with scripted replies, so no credits are spent. They cover:
  - tool inputs that are unknown, extra or malformed, rejected before running
  - missing items returned as errors Claude can read
  - the loop running a tool and then answering, with the tool result sent back
  - the round limit stopping a loop that never ends
  - refusals returned safely
  - the recommendation endpoint returning a validated structure, and 404 for a missing field
- Ruff lint is clean.

**Open items**
- Live check: a real recommendation and a tool-using question, each costing a fraction of a rupee.
- Soil, weather and alert tools, once their tables exist.
- A UI for recommendations. We agreed to build the backend first and then the UI, so this follows once you confirm the backend.

## Phase 7: Vision and PDFs

**Goal:** diagnose disease from photos and read soil reports.

**Plan**
- Image input for disease diagnosis
- PDF input for soil reports, using the Files API and citations

---

## Phase 8: Caching and batches

**Goal:** lower the cost of repeated and bulk work.

**Plan**
- Prompt caching for the long agronomy prompt
- Message Batches for nightly risk scoring (50% cheaper)

---

## Phase 9: MCP server

**Goal:** let Claude Desktop read farm data.

**Plan**
- MCP server exposing farm and field read tools

---

## Phase 10: Multi-agent orchestrator

**Goal:** soil, weather and disease agents under one coordinator.

**Plan**
- Specialist agents, each with one job
- Orchestrator on `claude-sonnet-5-5`
- Graceful fallback when an agent fails

---

## Phase 11: React UI and security

**Goal:** a secure web app for farms, fields, crops and recommendations.

**Plan**
- React + TypeScript + Vite, TanStack Router and Query, Tailwind and shadcn/ui
- Login with httpOnly cookies, CSRF protection, strict Content Security Policy
- Role-based screens, enforced again by the API
- Playwright end-to-end tests
