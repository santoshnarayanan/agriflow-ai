# AGRIFLOW-AI Phases

> One section per phase: what it aims to do, what was built, and how it was checked.
> Status: **Done**, **In progress**, or **Planned**.
> Each planned phase lists the Claude features and AI engineering concepts it teaches, so the project doubles as CCA exam practice.

## 1. Roadmap

```mermaid
flowchart TB
    subgraph foundation[Foundation - done]
        p1[1 Scaffold] --> p2[2 Database] --> p3[3 Repositories] --> p4[4 API]
        p4 --> p5[5 Chat and UI] --> p6[6 Structured output and tools]
    end
    subgraph claude[Claude features]
        p7[7 Vision and PDFs] --> p8[8 RAG with citations]
        p8 --> p9[9 Cost, caching and evals]
        p9 --> p95[9.5 Batch answers in the database]
        p9 --> p11[11 MCP server]
        p11 --> p12[12 Multi-agent orchestrator]
        p12 --> p13[13 Feedback and adaptive ranking]
    end
    subgraph platform[AI engineering and data]
        p10[10 Time-series data and forecasting]
        p14[14 Guardrails and approvals]
        p15[15 Observability and cost]
        p16[16 Open-source models]
        p17[17 Computer vision model]
    end
    subgraph product[Product and deployment]
        p18[18 Full UI and security] --> p19[19 Containers and Kubernetes]
        p19 --> p20[20 Events with Redpanda]
        p20 --> p21[21 Durable workflows]
        p21 --> p22[22 Platform gateway GaaS]
    end
    p6 --> p7
    p9 --> p10
    p13 --> p14
    p15 --> p16
    p13 --> p18

    classDef done fill:#c8e6c9,stroke:#2e7d32,color:#000
    classDef planned fill:#f5f5f5,stroke:#9e9e9e,stroke-dasharray:5 5,color:#555
    class p1,p2,p3,p4,p5,p6 done
    class p7 done
    class p8 done
    class p9,p95,p10 done
    class p11,p12,p13,p14,p15,p16,p17,p18,p19,p20,p21,p22 planned
```

## 2. Summary

| # | Phase | Goal | Status | Branch |
|---|---|---|---|---|
| 1 | Scaffold | Project structure, config, first Claude call | Done | `main` |
| 2 | Database and domain | Farm, Field, Crop stored in PostgreSQL | Done | `phase-2-domain-db` |
| 3 | Repository and service | Clean data access and business rules | Done | `feature/phase-3-repo-service` |
| 4 | API | FastAPI routes for farms, fields, crops | Done | `feature/phase-4-api` |
| 5 | Chat and minimal UI | Streaming agronomist chat with a first React screen | Done | `feature/phase-5-chat` |
| 6 | Structured output and tools | Typed recommendations; assistant that looks up farm data | Done | `feature/phase-6-tools` |
| 7 | Vision and PDFs | Diagnose photos, read soil reports, cite the source | Done | feature/phase-7-vision-pdf |
| 8 | RAG with citations | Answers grounded in a knowledge base, with sources | Done | feature/phase-8-rag |
| 9 | Cost, caching and evals | Prompt caching, Batches, token budgets, an evaluation gate | Done (batch charge confirmed on the Console, 29 November 2026) | feature/phase-9-cost-evals |
| 9.5 | Batch answers in the database | Nightly batch answers stored per field, with the newest shown on the Fields screen | Done | feature/phase-9-5-batch-results |
| 10 | Time-series data and forecasting | TimescaleDB, sensor and weather tools, a forecasting baseline | Done (simulated data) | feature/phase-10-timeseries |
| 11 | MCP server | Farm data available to Claude Desktop and other MCP clients | Done (checked over stdio, in the MCP Inspector and in Claude Desktop, 22 December 2026) | feature/phase-11-weather-tool |
| 12 | Multi-agent orchestrator | Soil, weather and disease agents under one coordinator | Planned | |
| 13 | Feedback and adaptive ranking | Learn from accept and reject decisions | Planned | |
| 14 | Guardrails and approvals | Human sign-off for actions; prompt-injection and safety checks | Planned | |
| 15 | Observability and cost | Tracing, per-feature cost, dashboards | Planned | |
| 16 | Open-source models | Local models in Podman, compared with Claude on the same evals | Planned | |
| 17 | Computer vision model | A dedicated disease-detection model, compared with Claude vision | Planned | |
| 18 | Full UI and security | Design system, login, roles, secure cookies | Planned | |
| 19 | Containers and Kubernetes | Pods and Kubernetes on Podman | Planned | |
| 20 | Events with Redpanda | Domain events and downstream consumers | Planned | |
| 21 | Durable workflows | Temporal for long, retried jobs | Planned | |
| 22 | Platform gateway (GaaS) | One governed entry point for all generative features | Planned | |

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
- No authentication yet. It arrives with the full React UI in Phase 18.

---

## Phase 5: Chat with streaming and minimal UI

**Goal:** an agronomist assistant that streams its answer as it's written, with a first screen to try it in. Login and the full security work stay in Phase 18.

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
- Login, cookies and CSRF protection arrive in Phase 18.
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
- Soil, weather and alert tools arrive in Phase 10, once the time-series tables exist.
- UI: built in Phase 7 (see below). Recommendations are on the Fields screen; the assistant is on the Assistant screen.

## Phase 7: Vision and PDFs

**Goal:** diagnose crop problems from photos, and read soil reports with citations.

**Built (backend and screens)**
- Screens in the React app (`frontend/`), added to the navigation bar:
  - **Fields:** choose a farm, add a field, and get a recommendation for each field
  - **Assistant:** ask a question, see the answer and which tools it used
  - **Photo check:** upload a photo, optionally tied to a field, and see the assessment with an expert notice
  - **Soil report:** upload a PDF, ask a question, and see the answer with the quoted passages and page numbers
- Upload size limits are also checked in the browser before sending, to give quick feedback.
- `POST /diagnoses`: upload a crop photo (JPEG, PNG or WebP, up to 5 MB), optionally with a field id. Claude's vision returns a structured assessment: summary, likely issues, confidence, safe next steps, what the photo cannot show, and whether to seek an expert.
- `POST /soil-reports/ask`: upload a PDF (up to 10 MB) and ask a question. The answer comes with page citations from Claude's citations feature.
- `documents/validation.py`: uploads are checked by their contents (magic bytes), not by file name or declared type. Size is limited before the file is read fully into memory.
- Documents are treated as data. The system prompts tell Claude to ignore instructions written inside a photo or report.
- Diagnosis is framed as a starting point for an expert, never a certain diagnosis.

**Claude features used:** image input, PDF document input (base64), citations on document blocks, structured output for the diagnosis.

**AI engineering concepts practised:** input validation at the edge, limits on size and type, prompt-injection awareness for document text, and "seek an expert" as a safety behaviour.

**How it was checked**
- 72 tests pass in total. 14 are new, in mock mode and with a fake SDK client:
  - real JPEG, PNG and WebP are accepted; text renamed as an image is rejected; empty and oversized files are rejected
  - a PDF must start with its header; oversized PDFs are rejected
  - the diagnosis endpoint returns the structure; an unknown field returns 404
  - the image is sent as an image block with its detected media type
  - the PDF request has citations enabled, and page locations map to the answer
- Ruff lint is clean.

**Not in this phase**
- The Files API (upload once, reuse the file id). Phase 7 sends each PDF inline. Add the Files API when the same report is asked about many times, which is the cost case for Phase 9.

**Open items**
- Live check: one photo and one report, each costing a fraction of a rupee.
- Evaluation set: 10 to 20 labelled photos and reports, with expected answers, to start the gate in Phase 9.
- Live check in the browser: one photo, one report, one recommendation. Each costs a fraction of a rupee.
- Found in live testing: Haiku's hidden reasoning used the whole output budget on a long report, so answers came back blank. Document questions now turn thinking off, use low effort, and get a larger limit (`AGRIFLOW_MAX_DOCUMENT_TOKENS`, default 1500). A cut-off answer shows a clear message.
- Found in live testing: a scanned PDF gave no citations. Typed PDFs should cite pages; check this with one typed report before relying on citations.

---

## Phase 8: RAG with citations

**Goal:** answer questions from a knowledge base of documents (agronomy guides, extension bulletins, the project's own reports), and only from passages that are relevant. Each answer names the document and page it came from.

**Built**
- Documents are split into passages of about 900 characters, with a small overlap. Each passage keeps its page number (`knowledge/chunking.py`). Scanned PDFs with no text layer are refused with a clear message.
- Passages are embedded with Voyage AI's `voyage-4` model, 1024 numbers each (`embeddings/voyage.py`). Documents and questions use different input types, as the model expects.
- Passages are stored in PostgreSQL with the pgvector extension, with an HNSW index for fast similarity search (`db/models.py`, migration `add knowledge chunks with pgvector`).
- Search returns the four closest passages, and drops any below the minimum similarity (`AGRIFLOW_MIN_SIMILARITY`, default 0.35).
- Claude answers from those passages only, with the passage numbers in square brackets. If nothing is relevant, it returns "not found" and never calls Claude to guess.
- Routes: `POST /knowledge/documents` (add a PDF), `GET /knowledge/documents` (list with counts), `POST /knowledge/ask` (question and answer with sources).

**Infrastructure changes**
- The database container now uses the `pgvector/pgvector:pg18` image on the same data volume. Existing data was kept. The extension is enabled in both the development and test databases.
- Voyage AI is a separate service from Claude. Its key is `VOYAGE_API_KEY` in `.env`, and it is billed separately (currently within a free allowance for `voyage-4`).

**Settings found and fixed on the way**
- `.env` values with the `AGRIFLOW_` prefix were being ignored. Every setting now accepts both its `AGRIFLOW_` name and its plain name, and a test checks this.

**Claude features used:** plain text answers from supplied passages, with thinking off and low effort. Passages are treated as data, and the prompt asks Claude to ignore instructions inside them.

**AI engineering concepts practised:** chunking and overlap, embeddings and their input types, vector search with an index, a relevance threshold, grounding, and refusing rather than guessing.

**How it was checked**
- 90 tests pass in total. 15 are new, in mock mode:
  - chunks respect the length limit and keep their page numbers; empty pages are skipped
  - a PDF is read page by page; a PDF with no text is refused
  - identical text gives identical vectors, and the vectors are normalised
  - an exact passage is found and cited with its page; an unrelated question is refused
  - the Claude passage call sends labelled passages with thinking off
  - upload, list, ask and the refusal paths work through the API
- A live check on the test database: a two-page document was embedded, the right page was found and cited, the answer stayed within the passages, and an unrelated question was refused. The test rows were then cleared.
- Ruff lint is clean.

**Added after the first live test**
- The farm assistant can now call `search_knowledge`, so it cites the knowledge base instead of relying only on general knowledge. Tested with the Kentucky wheat guide: the answer quotes page 5 for the nitrogen rule, which matches the PDF.
- The assistant's calls turn thinking off and use a 1500-token limit (`AGRIFLOW_MAX_AGENT_TOKENS`). A live answer that had been cut short now completes.

**Open items**
- Tune the minimum similarity and the chunk size with the evaluation set (Phase 9). The default of 0.35 is a starting point, not a measured value.
- Uploaded documents can't be deleted yet. Add removal once we know how documents will be managed.
- A UI for the knowledge base: upload, list and ask. We build the backend first, then the screen, as before.
- Check which of your real documents have a text layer. Scanned ones need OCR first.

---

## Phase 9: Cost, caching and evals

**Goal:** make the system cheap and measurable before it grows further.

**Claude features:** prompt caching (the long agronomist rules and tool list), Message Batches for bulk work, token counting, `effort` settings per task, the Models API for capability checks, and context editing or compaction for long chats.

**AI engineering concepts:**
- Cost per completed task, not per request
- An evaluation harness: graders, pass criteria, and LLM-as-judge with spot checks
- Regression gate: no release that drops the eval score
- Prompt versioning, so every change can be compared with the last

**Done when:** repeated requests show cache hits, a nightly batch scores all fields at half price, and the eval gate runs on every change.

---

**Built so far: the evaluation set**
- `evals/cases.json`: 14 fixed questions across the chat, assistant, knowledge base and soil report screens. Each has expected facts: text that must or must not appear, the page a source should cite, the tools the assistant should use, or a refusal.
- `evals/fixtures/soil_report_fixture.pdf`: a soil report with known values (Field PHN10: pH 6.2, phosphorus 48 ppm; Field 5342: pH 8.2, phosphorus 33 ppm). Expected answers are exact, so the checks are certain.
- Knowledge base cases use the Kentucky wheat guide, when it is uploaded. Cases whose data is missing are skipped, not failed.
- Scoring is rule-based (`evals/scoring.py`): it is free and repeatable. AI judging is not used yet.
- Results are saved to `evals/results/` (not committed).
- Tests check the cases and the scoring without calling Claude (`tests/test_evals.py`).

**Baseline (live, 29 November 2026)**

Result: **14 of 14 cases passed**, with 0 failed and 0 errors. The model was Haiku 5.5 for Claude, and Voyage `voyage-4` for embeddings.

| Screen | Cases | Passed | What is checked |
|---|---|---|---|
| Knowledge base | 4 | 4 | Page 5 or 6 cited for the fertilizer question, stand threshold of 25 plants per square foot, nitrogen rates, and a refusal for the rainfall question |
| Assistant | 3 | 3 | Hectares from the database (`list_fields`), the crop on Plot A (`list_crops`), and a cited fertilizer answer (`search_knowledge`) |
| Soil report | 5 | 5 | Exact values from the fixture (pH 6.2 and 8.2, phosphorus 48 ppm), no fertilizer recommended for Field 5342, and a refusal for the rainfall question |
| Chat | 2 | 2 | General pH guidance, and the crop on Plot A with a farm selected |

The result files are in `evals/results/` (not committed):
- `run-20261129-215726.json`: first run. 9 passed, and 5 errored because Voyage limited requests (see below).
- `run-20261129-220219.json`: the 5 cases that errored, re-run after the pause was added. All 5 passed.

**What was done in this testing**

1. **Ran the full set live.** The runner calls the real services and scores each answer against its rules. Calling Claude requires `--live`.
2. **Found a limit on Voyage.** Without a payment method, Voyage allows 3 requests a minute. The knowledge base cases each make one request, so 5 of the 14 failed with a rate-limit error. The soil report, assistant and chat cases were not affected.
3. **Made the runner resilient.** A failing case is now recorded as an error and the run carries on, rather than stopping. The runner also prints a count of errors.
4. **Paused between Voyage requests.** The embedding client now waits so requests are at least 21 seconds apart (`AGRIFLOW_VOYAGE_MIN_INTERVAL_SECONDS`). That stays under the limit without adding a payment method. The Voyage activity shows 14 requests and 7,567 tokens, well within the 200 million free tokens for `voyage-4`.
5. **Re-ran the five cases** with the pause. All five passed.
6. **Checked the code.** Tests pass (110), and lint is clean.

**What the baseline is for.** It's the score every Phase 9 change is compared against. The cost work (caching, search limits, token counting, batches) must keep these 14 passing, and the cost per question should be measured on the same set before and after.

**Not scored yet.** The answers were checked by rules only, so wording and reasoning aren't judged. AI judging with spot checks is the next evaluation step.

**Cost measurement and prompt caching (live, 29 November 2026)**

Every Claude call now records its input, output, cached-read and cached-write tokens, and an estimated cost. The evaluation runner adds these up per case and per run.

| Run | Estimated cost | Passed |
|---|---|---|
| Baseline, before caching | $0.0046 | 14 of 14 |
| After caching | $0.0031 | 14 of 14 |

About a third less, with no change in results.

**What caching does here**
- **Soil report:** the same 3,459-token report is sent with each question. The first question writes it to the cache, and the next four read it, at about a tenth of the input price. Those four cases fell from around $0.0004 each to under $0.0002.
- **Assistant tool loop:** the instructions and the tool list are the same on every round, so rounds after the first read them from the cache (about 3,200 tokens on the fertilizer and crop cases).
- **Not cached:** knowledge base passages and chat history. They differ for each question, so caching them wouldn't reuse anything.

**Points to keep in mind**
- The cache lasts five minutes, so the savings depend on questions arriving close together. Cases run back to back benefit most.
- Answer length varies from run to run, so a single run can move a case up or down slightly. The total over the set is the more reliable figure.
- The cache write costs slightly more than a normal input, so caching only pays off when the same content is reused.

**Still to do in Phase 9:** the nightly batch, the eval gate on every change, token counting and photo resizing, the Phase 8 search cost on an empty knowledge base, and effort settings per feature.

---

**Built: the evaluation gate**
- `evals/gate.py` compares a run with `evals/baseline.json`, the list of case ids that passed in the last accepted run. A change is rejected if any of them now fails or errors.
- `python -m evals --live --gate` runs the set and exits with an error on a regression. `--update-baseline` records the current passes, and only runs when asked.
- The baseline file is committed to Git, so every change is compared against the same reference. The full results stay local.
- The gate runs by hand before a change is merged. Running it automatically on every push needs a CI service with the API keys stored as secrets, which is a later step.
- Tests check the comparison rules and the baseline file (`tests/test_gate.py`) without calling Claude.

**Built: the rest of Phase 9 (30 November 2026)**

- **No search when the knowledge base is empty.** `ToolExecutor.definitions()` leaves out `search_knowledge` when no document is stored, so a question takes one round instead of two. The two `to revisit` items from Phase 8 are now built.
- **General answers are labelled.** When no passage matches, the assistant says the documents do not cover the question, gives general guidance, and labels it as general knowledge. Case `assistant_general_labelled` checks this.
- **Effort set for every feature.** Chat and structured answers (recommendations and photo checks) now use thinking off and low effort, like the document, passage and tool features. The live gate passed after the change, with the cost falling to $0.0030 for the set.
- **Photo preparation.** Photos whose longest side is over 1,024 pixels are shrunk before sending. A 3,000 by 2,000 test photo fell from 4,733 input tokens to 954, measured with the live token-count call, an 80% reduction. Pillow is now a declared dependency.
- **Nightly batch of field recommendations.** `python -m agriflow.batch submit` sends one batch request per field at the batch price, and `collect` saves each result after it ends. Each result is checked against the same recommendation format as the live call. Results are stored in `batch_runs/`, which is git-ignored.
- **Gate baseline extended.** The baseline now holds the 15 cases that pass, including the labelling case.
- **Batch verified live.** A one-field batch was submitted, ended, and saved a valid recommendation. The cost log applies the batch discount (half price), so the estimate matches the batch rate. The batch charge is confirmed: the Console cost export for 29 November 2026 has batch rows totalling $0.00016.

**Found and fixed during live testing**
- The first batch request failed: the batch API needs the output schema to be closed (`additionalProperties` set to false). The fix is in place, and a test now checks it.
- A page-citation rule was too strict about spacing (`p.5` and `p. 5`). The rule now accepts both. The answer itself was correct.
- Voyage's three-requests-a-minute limit applies across separate runs, not just within one. Wait about a minute and a half between runs that use embeddings.

**Crop lookup fixed (30 November 2026).** The assistant now checks a field's crops with list_crops before saying what is or is not planted. A second crop case (assistant_crop_sown_check) was added, and the fertilizer question also looks up crops. The gate passed 16 of 16, at an estimated $0.0037, and the baseline holds all 16 cases.

---

**Resolved from the Phase 8 notes (built 30 November 2026)**
- Token cost of the farm assistant: each tool or knowledge search adds a full round trip, so a question that searches an empty knowledge base costs more than a general answer would. Options: leave `search_knowledge` out of the tool list when no documents exist, limit searches to one per question, and use prompt caching for the stable instructions and tool list. Measure the cost per question in the evaluation set before and after.
- Assistant answers when no document matches: test whether it answers from general knowledge and labels that clearly, instead of stopping at "the documents do not cover it".

---

## Phase 9.5: Batch answers in the database

**Goal:** keep each nightly-batch answer in the database, one row per field per batch, and show the newest one on the Fields screen. This replaces the per-field JSON files that Phase 9 wrote to `batch_runs/`, so the database is the only copy.

**Status (19 December 2026): done.** Built on `feature/phase-9-5-batch-results`, merged to `main` after the checks below. Nothing in the live recommendation changed.

Built:
- Migration `a3f1c9e27d40`: table `batch_answers`, with a unique pair of field and batch, and an index on each. Applied and rolled back cleanly on the dev database.
- `BatchAnswerRow` (`db/models.py`), `BatchAnswerRepository` (the only code that reads or writes the table), `BatchAnswerService` (records a submission and each result, and serves the newest saved answer), and the view model `BatchAnswerView` (`domain/batch_answer.py`).
- Submit: one `pending` row per field, holding the exact text sent to Claude (`field_context`), written right after the batch is accepted. Phase 9.5 later removed `last_batch.json`: collect reads the newest batch id from this table (see the batch-id change below).
- Collect: each result finishes its row as `saved` (with the answer, tokens and cost) or `failed` (with the reason). Collecting a batch twice saves nothing the second time.
- Read route `GET /fields/{id}/batch-answer`: the newest saved answer, with a `stale` flag. It returns 404 when there is none. It calls no Claude.
- Fields screen: the saved batch answer shows above the live answer, with its date. When the field changed since the batch, a notice says so and points to the live button.
- Removed: `batch_runs/<batch id>/<field id>.json` and `usage.json`. Their contents are now columns on `batch_answers`.
- Removed: `batch_runs/last_batch.json`. Collect reads the newest batch id from `batch_answers`. If the rows can't be saved after the batch is sent, the error names the batch id so it can be found in the Console.

Verified:
- `pytest`: 198 tests pass, including 7 new ones. The batch tests cover the request shape, submit recording, collect saving valid answers and recording bad ones, token and price storage, collecting twice, progress while running, and the clear error before any submit. The route tests cover 404, the saved answer, and the stale flag after a field change.
- `ruff check .` passes. `npm run build` and the TypeScript check pass.
- `alembic upgrade head`, `downgrade -1` and `upgrade head` run cleanly on the dev database.

Open items:
- A live batch has not been run since this change. Run `submit` and `collect` once on a small set of fields, then check the rows and the cost on the Console.
- `alembic check` reports four TimescaleDB index differences (`*_observed_at_idx` on the reading tables). They predate this phase and come from TimescaleDB's own indexes, not from the batch table.
- Temporal (Phase 21) is the likely home for the batch's waiting and retries. The table and screen would stay the same.

**Done when:** a field's latest batch answer appears on the Fields screen with its date, and a changed field is flagged. Met in tests; the live round trip is still open.

---

## Phase 10: Time-series data and forecasting

**Goal:** store sensor, weather and irrigation readings in TimescaleDB, and give the agents soil and weather tools.

**Claude features:** new read-only tools (`get_soil_moisture`, `get_weather`), with the code execution server tool for simple statistics on the readings.

**AI engineering concepts:**
- Hypertables, compression and retention policies, continuous aggregates
- A classical forecasting baseline (for example, a simple seasonal model) to compare with Claude's reasoning
- Separation of ML predictions from LLM explanations

**Done when:** a question about soil moisture uses real readings from the last 7 days, and the forecast beats a naive baseline on held-out data.

**Revised done-when (decided 5 December 2026):** the 7-day backtest uses stored readings, and at a 24-hour horizon the seasonal model beats persistence on at least 60% of fresh simulated seeds (200 to 399). The original criterion, beating persistence on every seed, was not met. The 60% threshold was set after seeing those results, and the user chose the change. Real per-field readings should replace the simulated ones when sensors exist.

**Status (6 December 2026): done, with the caveats below.** All readings are simulated, and the 168-hour forecast test is not met. Real sensor data should replace the simulated readings before the forecast is relied on. The open items are carried forward and listed under "Carried forward".

Built:
- Migration `3e8b1d6f0a24`: `soil_moisture_readings` and `weather_readings` as TimescaleDB hypertables (7-day chunks), compression after 7 days, retention of 2 years.
- Migration `c4a7e2f19b30`: `soil_temperature_readings` as a TimescaleDB hypertable, with the same compression and retention. Tool `get_soil_temperature`, with the simulated source labelled.
- Repository and service: `ReadingRepository` (idempotent inserts), `ReadingService` (summaries, soil backtest).
- Tools `get_soil_moisture`, `get_soil_temperature`, `get_soil_moisture_forecast` and `get_weather`. Each result carries its `source`; `simulated` must be said in the answer.
- Forecast baseline in `agriflow.forecasting`: a seasonal model (last 24 hours' level plus learnt hour-of-day shape) against persistence, scored on a held-out 7 days. Pure Python, no Claude.
- Seed script `scripts/seed_readings.py` with a deterministic simulator. No real sensors exist yet.
- Read-only endpoints (`src/agriflow/api/routes/readings.py`): soil moisture (`/fields/{id}/soil-moisture`), the daily aggregate (`/soil-moisture/daily`), soil temperature, the forecast (`/soil-moisture/forecast`), the forecast scorecard (`/soil-moisture/scorecard`), irrigation (`/fields/{id}/irrigation`) and weather (`/farms/{id}/weather`). Each response has a `sources` list, so simulated data stays labelled.
- Scorecard: the seasonal model against "same as now" over one holdout window (default 168 hours). This is not the 24-hour test across seeds, and the response says so.
- Readings screen in the React app (`frontend/src/components/ReadingsScreen.tsx`): a soil moisture chart with the daily range, the daily mean, the 24-hour forecast and irrigation markers; the scorecard; irrigation totals; and a rain chart. Plain SVG, no new dependency. A notice appears when the latest reading is more than a day old.
- Tests: 20 forecast and tool tests pass without a database. Endpoint tests in `tests/test_readings_api.py` and daily aggregate tests in `tests/test_readings_db.py` need the database.
- Database running: Podman 6.2.1 on this Mac, TimescaleDB 2.32.2 with pgvector 0.8.7 (`timescale/timescaledb-ha:pg18`). Migrations apply and roll back. Hypertables and the compression and retention jobs are in place. All 190 tests pass, including the database tests (last run on this branch, with the Podman database running).

Open:
- The forecast does not yet meet the done-when test. The seasonal model is anchored on the latest reading and adds a damped drift (0.9 per hour, from the median daily change over 14 days). Results over 200 simulated seeds with a 7-day holdout: tuning seeds 0 to 199 beat persistence on 136 seeds at 24 hours (median +13.3%) and 138 at 168 hours (median +3.3%). Fresh seeds 200 to 399, not used for tuning, give 124 at 24 hours (median +9.8%) and 146 at 168 hours (median +5.2%). Undamped drift was unstable at 168 hours (69 seeds), so the damping is required. The original every-seed test was replaced by the revised 24-hour test above.
- Continuous aggregate `soil_moisture_daily` (migration `5b9d0c2a7f41`, SQL in `agriflow.db.aggregates`): daily mean, min, max and count per field and depth, refreshed hourly over the last 30 days by a TimescaleDB policy. Read by `ReadingRepository.soil_daily_since` and `ReadingService.soil_moisture_daily`, exposed at `/fields/{id}/soil-moisture/daily` and used by the Readings screen. The Assistant's tools do not read it yet.
- Irrigation events: migration `7d2a9e4c1b58` (`irrigation_events` hypertable, same compression and retention), `IrrigationEvent`, `ReadingService.irrigation_summary`, the `get_irrigation` tool, and seeded simulated waterings every third day.
- Import path for real readings: `scripts/import_readings.py` reads a CSV (`--kind` soil_moisture, soil_temperature, weather or irrigation). It checks every row first and stores nothing if any row is wrong. Rows labelled `simulated` are refused, and unknown field or farm ids are refused. The parser is tested; the script has not been run on a real file yet.
- Code execution server tool (`code_execution_20260521`, no beta header): added to the Assistant's tools only when `AGRIFLOW_CODE_EXECUTION=true`. On by default (`AGRIFLOW_CODE_EXECUTION=false` turns it off). `pause_turn` is handled. The evaluation gate passed 21 of 21 cases with it on.
- Pytest runs from the project root (`pythonpath = ["src", "."]`), so `tests/test_evals.py` and `tests/test_gate.py` now collect with plain `pytest`.

Carried forward (not blocking completion):
- Voyage AI payment method, to remove the 3 requests-per-minute limit (a decision for the owner of the key).
- The original Green Valley wheat document is unknown; the loaded text is synthetic.
- The forecast does not reliably beat persistence at 168 hours (138 of 200 on tuning seeds, 146 of 200 on fresh seeds). The 24-hour test is met (124 of 200 fresh seeds, 62%).
- The daily aggregate is not used by the agents or the service yet.
- Irrigation and weather are not used by the forecast.

---

## Phase 11: MCP server

**Goal:** expose the farm data through the Model Context Protocol, so Claude Desktop and other clients can use it.

```mermaid
flowchart LR
    client[Client: Claude Desktop] -->|asks what is offered| srv[agriflow server]
    srv -->|tools, resource, prompt| client
    client -->|calls one tool, after your approval| srv
    srv --> db[(Database)]
    srv --> om[Open-Meteo weather]
```

**Status (22 December 2026): done.** The server runs over stdio, lists its eight tools, offers one resource and one prompt, and returns real data from the database. The MCP Inspector has been run. Claude Desktop lists the farms and returns the Green Valley forecast after each call is approved.

Built:
- `src/agriflow/mcp_server/`: `tools.py` holds the tool functions. Each takes a database session and returns JSON-ready data, and they reuse the existing services, so the rules are not copied. `server.py` registers them with the MCP SDK. `__main__.py` starts the server: `python -m agriflow.mcp_server`.
- Four read-only farm and batch tools: `list_farms`, `list_fields(farm_id)`, `get_field(field_id)` (with crops), and `get_batch_answer(field_id)` (the saved nightly-batch answer, with its stale flag). Each is marked `readOnlyHint` and not destructive.
- Farms can store optional coordinates (`latitude`, `longitude`), added by migration `b7c2d9a41e05`. They are set through `PUT /farms/{id}`. `get_farm_weather(farm_id, days)` uses them, and says so when a farm has none.
- One resource, `agriflow://farms/summary`: a plain-text list of farms and fields, for clients that read context directly.
- One prompt, `morning_review`: a ready-made check of every field's soil moisture and irrigation, plus the weather for farms with coordinates.
- Two read-only readings tools, reusing `ReadingService` (the same summaries the Assistant uses): `soil_moisture_summary(field_id, days)` gives the latest reading, the range and a daily average for 1 to 30 days; `irrigation_summary(field_id, days)` gives the watering events and the total water applied in mm. An unknown field or an out-of-range `days` becomes a clear message.
- A fifth tool, `get_weather_forecast(latitude, longitude, days)`, reads live weather from Open-Meteo (`src/agriflow/weather/open_meteo.py`). It is marked `openWorldHint`, because it reaches a public service. Open-Meteo needs no key. Inputs are checked before the call, the call has a 10-second timeout, and any failure becomes one clear message. Attribution (CC BY 4.0) is included in each result.
- The tools never call Claude. The batch answer is read from the table, so using the server costs nothing.
- The weather tool is the only one that reaches outside the app. It sends the coordinates you give it, and nothing about the farm.
- Dependency: `mcp>=1.2,<2`. Version 2 of the SDK renamed the server class, and this code uses the version 1 API.

Verified:
- `pytest`: 225 tests pass. Phase 11 tests cover the farm tools, the weather client and tool (a mock HTTP transport, so they never touch the network), the readings tools (readings seeded relative to now), the farm coordinates, the resource and the prompt.
- `ruff check .` passes.
- Over stdio: the server answered the handshake and `tools/list` with all eight tools marked read-only, and `tools/call` returned the farm and a saved batch answer from the live database. The readings tools returned real numbers after 60 days of simulated readings were loaded (`scripts/seed_readings.py`). `get_farm_weather` returned a live forecast for Green Valley after its coordinates were set. The resource and the prompt both loaded.
- The MCP Inspector connected, listed the tools, and ran the weather tool with coordinates entered by hand.

Open items:
- Connected to Claude Desktop through the `mcpServers` entry in its configuration file. The setup is in the architecture doc, section 19.
- Not built: a satellite crop-health (NDVI) tool. It needs a satellite data source and its own checks, so it is a separate piece of work, not part of Phase 11.

**Done when:** Claude Desktop can list fields and answer a question using the MCP server, with read-only scope. Met over stdio and in Claude Desktop (22 December 2026).

---

## Phase 12: Multi-agent orchestrator

**Goal:** three specialist agents (soil, weather, disease) under one coordinator, with graceful failure.

**Claude features:** subagent patterns, a coordinator on `claude-sonnet-5-5`, specialists on Haiku, and a comparison with Managed Agents and the Claude Agent SDK, which are separate products.

**AI engineering concepts:**
- Each agent has one job and one tool set
- Failure isolation: if one agent fails, the others still answer, and the user is told what is missing
- Cost budget per run and a maximum number of hand-offs

**Done when:** an agent can be switched off and the coordinator still returns a useful answer, saying what is missing.

---

## Phase 13: Feedback and adaptive ranking

**Goal:** learn from what farmers accept or reject.

**Claude features:** the memory tool (`memory_20250818`) for per-farm preferences, and few-shot examples drawn from accepted recommendations.

**AI engineering concepts:**
- Store every accept or reject as a labelled outcome
- A contextual bandit to choose which recommendation to show first (a practical form of reinforcement learning; we do not train model weights)
- Adjust the scores of rejected options and raise accepted ones, as in the interview example
- Measure the effect with a held-out group, not by feel

**Done when:** the ranking changes after feedback, and the eval set confirms the change is an improvement.

---

## Phase 14: Guardrails and approvals

**Goal:** no agent action happens without a human decision where it matters.

**Claude features:** the `refusal` stop reason, safety categories, and fallback behaviour.

**AI engineering concepts:**
- Human-in-the-loop approval for any action that changes data
- Prompt-injection defences: untrusted text from documents and sensors is never treated as instructions
- PII handling and redaction in logs
- Rate limits per user and per farm

**Done when:** an agent that tries to create an alert without approval is stopped, and the attempt is logged.

---

## Phase 15: Observability and cost

**Goal:** see what every request did, and what it cost.

**Claude features:** the Usage and Cost Analytics API, and the cache diagnostics header.

**AI engineering concepts:** OpenTelemetry traces for each model call and tool call, latency and token dashboards, cost per feature and per farm, and alerts when cost or error rates go up.

**Done when:** one question produces a trace that shows each model call, each tool call, and the cost.

---

## Phase 16: Open-source models

**Goal:** run a local model in Podman, and compare it with Claude on the same evals.

**Claude features:** none directly. This phase is about knowing when Claude is the right choice.

**AI engineering concepts:** model routing (cheap local model for simple tasks, Claude for hard ones), quality and cost trade-offs, and fine-tuning. I'm not certain which fine-tuning options are open to you for Claude, so check current availability before planning that part.

**Done when:** the eval report shows which tasks the local model can handle, and routing sends those tasks to it.

---

## Phase 17: Computer vision model

**Goal:** a dedicated image model for disease detection.

**Claude features:** Claude vision as the comparison baseline.

**AI engineering concepts:** dataset labelling, train and test splits, precision and recall, and comparing a specialist model with a general one on the same photos.

**Done when:** the report shows where each approach is better, and the system uses the better one for each case.

---

## Phase 18: Full UI and security

**Goal:** a complete web app: farms, fields, crops, dashboards, recommendations and chat.

**Claude features:** none new. The UI shows Claude's output safely.

**Work:**
- Design step first: wireframes in `docs/architecture.md`, then design tokens (colour, spacing, type), then components
- React, TypeScript, Vite, TanStack Router and Query, Tailwind with shadcn/ui
- Login with httpOnly cookies, CSRF protection, a strict Content Security Policy, role-based screens enforced by the API
- Accessibility: keyboard navigation, contrast, screen-reader labels
- Playwright end-to-end tests

**Done when:** a new user can sign in, create a farm, ask the assistant, and approve a recommendation.

---

## Phase 19: Containers and Kubernetes

**Goal:** run the whole system as pods, on Podman and then on Kubernetes.

**Work:**
- Images for the API and the UI, and the database in the same compose file
- `podman kube generate` turns running containers into Kubernetes YAML; `podman kube play` runs it
- Kubernetes Secrets replace `.env`; the database gets persistent storage
- Health checks use `/health`; resource limits set

**Done when:** the system runs from the Kubernetes YAML, and survives a pod restart.

---

## Phase 20: Events with Redpanda

**Goal:** tell other systems what happened, without them asking.

**Work:**
- Domain events (`FarmCreated`, `RecommendationCreated`, `AlertRaised`, and so on)
- The outbox pattern: each event is written in the same transaction as the change, then a relay publishes it
- Redpanda in Podman, with the first consumer: alert notifications

**Done when:** an alert reaches a notifier that was added without changing the API code.

---

## Phase 21: Durable workflows

**Goal:** long, retried jobs that survive restarts.

**Work:** Temporal workflows for nightly risk scoring and the batch jobs from Phase 9.

**Note from Phase 9.5 (revisit here):** the nightly batch waits up to a day, then collects and saves its answers. Today that waiting is a manual `collect` run, and a failed run is not retried. Temporal would make submit, wait, collect and save one durable workflow with retries. The `batch_answers` table and the Fields screen would stay the same. Decide here whether the batch is enough of a case for Temporal. Retries with limits, timeouts, and a visible history of each run.

**Done when:** a job that fails midway resumes from the last step after a restart.

---

## Phase 22: Platform gateway (GaaS)

**Goal:** one governed entry point for every generative feature.

**Work:** quotas per farm, usage logging, model routing, guardrails from Phase 14 applied once, and MCP clients calling the same gateway.

**Done when:** every feature in the app goes through the gateway, and its usage is visible in one place.

---

## Cross-cutting from Phase 7 onward

- **Evaluation:** each phase adds cases to the eval set, and the gate from Phase 9 applies to every later change.
- **Claude Code setup:** hooks (for example, running tests after each edit) and a subagent for code review are added alongside Phase 9.
- **Documentation:** each phase updates this file and `docs/architecture.md`. The other markdown files change only when a rule, a command or the status changes.

## Exam topics mapped to phases

| CCA topic | Where it is practised |
|---|---|
| Prompt engineering and system prompts | Phases 5, 9 |
| Structured output and validation | Phase 6 |
| Tool design and the agentic loop | Phases 6, 10, 12 |
| MCP | Phase 11 |
| Multi-agent architecture | Phase 12 |
| Context management (trimming, compaction, memory) | Phases 5, 9, 13 |
| Citations and retrieval | Phases 7, 8 |
| Reliability and error handling | Phases 6, 12, 14 |
| Cost and latency | Phases 9, 15 |
| Evaluation | Phases 7, 9 |
| Safety and human oversight | Phase 14 |
| Production deployment | Phases 19, 20, 21 |
