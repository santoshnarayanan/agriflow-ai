# AGRIFLOW-AI Architecture

> Living document. Updated at the end of every phase. Last updated: **Phase 7**.
> Legend: green = built, grey dashed = planned.

## 1. What the system does

AGRIFLOW-AI helps farmers and agronomists manage farms, fields and crops. Later it adds AI features: an agronomist chat, risk alerts, and recommendations built on Claude.

## 2. Big picture

```mermaid
flowchart LR
    user([Farmer / Agronomist]) --> ui[React UI]
    ui -->|HTTPS JSON| api[FastAPI backend]
    api --> svc[Services]
    svc --> repo[Repositories]
    repo --> db[(PostgreSQL 18<br/>in Podman)]
    svc --> claude[Claude layer<br/>agriflow.claude]
    claude --> anthropic[(Anthropic API)]

    classDef built fill:#c8e6c9,stroke:#2e7d32,color:#000
    classDef planned fill:#f5f5f5,stroke:#9e9e9e,stroke-dasharray:5 5,color:#555
    class db,claude,anthropic,svc,repo,api,ui built
```

Built so far: the database, the domain, the repositories, the services, the API, the Claude layer (with streaming), and a minimal chat UI. Phase 11 turns the UI into the full app with login and security.

## 3. Layers and folders

| Layer | Folder | Job | Rule |
|---|---|---|---|
| Domain | `src/agriflow/domain/` | Business shapes: Farm, Field, Crop | No database or network code |
| Database | `src/agriflow/db/` | SQLAlchemy tables and sessions | Only place that knows table layout |
| Repositories | `src/agriflow/repositories/` | Read and write rows, return domain models | Only layer that runs queries |
| Services | `src/agriflow/services/` | Business rules, raise domain errors | Never writes SQL directly |
| API | `src/agriflow/api/` | HTTP routes and request schemas | Thin: validate, call a service, return |
| Claude | `src/agriflow/claude/` | The only Anthropic SDK client | All model calls go through here |
| Agents | `src/agriflow/agents/` | Structured output models, read-only tools, the bounded tool loop | Uses Claude through the Claude layer |
| Documents | `src/agriflow/documents/` | Upload checks and schemas for photos and PDFs | Checks file contents before anything reaches Claude |
| UI | `frontend/` | React screens (minimal chat in Phase 5) | Never calls Anthropic directly |

## 4. Data model (built in Phase 2)

```mermaid
erDiagram
    FARM ||--o{ FIELD : has
    FIELD ||--o{ CROP : grows

    FARM {
        uuid id PK
        string name
        string region
        timestamptz created_at
    }
    FIELD {
        uuid id PK
        uuid farm_id FK
        string name
        float area_ha
        string soil_type
    }
    CROP {
        uuid id PK
        uuid field_id FK
        string name
        string variety
        date sown_on
        date harvested_on
    }
```

Deleting a farm deletes its fields and crops (cascade). A field's area is in hectares. A crop's harvest date can't come before its sowing date.

Later tables (weather, soil readings, irrigation, yield, disease, alerts) attach to a Field. They are added in later phases.

## 5. Where things run (your laptop)

```mermaid
flowchart TB
    subgraph laptop[Windows laptop]
        vscode[VS Code + Claude Code]
        app[agriflow Python app / tests]
        pgadmin[pgAdmin 4]
        native[(Native PostgreSQL 18<br/>port 5432)]
        subgraph podman[Podman machine]
            pod[(agriflow-db<br/>PostgreSQL 18<br/>port 5433)]
        end
    end
    app -->|127.0.0.1:5433| pod
    pgadmin -->|127.0.0.1:5433| pod
    pgadmin -.->|separate server| native
```

The Podman database and your native PostgreSQL are separate servers on different ports. Use `127.0.0.1` rather than `localhost`, because `localhost` adds a ten-second delay on Windows.

## 6. Request flow (planned)

```mermaid
sequenceDiagram
    actor U as User
    participant UI as React UI
    participant API as FastAPI
    participant S as Service
    participant R as Repository
    participant DB as PostgreSQL

    U->>UI: Create field
    UI->>API: POST /fields (JSON)
    API->>API: Validate with Pydantic
    API->>S: create_field(data)
    S->>R: save(field)
    R->>DB: INSERT
    DB-->>R: row id
    R-->>S: Field
    S-->>API: Field
    API-->>UI: 201 Created
    UI-->>U: Show new field
```

When a Claude feature is involved, the service calls `agriflow.claude` instead of a repository. The browser never talks to Anthropic.

## 7. Security and cost rules

- Secrets stay in `.env` (git-ignored). The API key is read only by the backend.
- The browser holds no secrets and calls only our API.
- Login tokens will live in httpOnly cookies, not `localStorage` (Phase 11).
- Every Claude call sets `max_tokens`, logs token usage, and uses the default model `claude-haiku-5-5`.
- Tests run offline or against the Podman test database. They never call Claude.

## 8. Tool-use loop (Phase 6)

```mermaid
flowchart LR
    q([Question]) --> ask[Ask Claude with tool list]
    ask --> stop{stop_reason?}
    stop -->|end_turn| out([Answer])
    stop -->|tool_use| run[Run tool<br/>validate input first]
    run --> back[Send tool result back]
    back --> count{Rounds left?}
    count -->|yes| ask
    count -->|no| limit([Stop: tool limit])
    stop -->|refusal or max_tokens| safe([Safe answer])
```

Every tool call is validated and read-only. A bad call returns an error result to Claude instead of stopping the loop.

## 9. Code structure: how the folders connect

Each box is a folder under `src/agriflow/`. Each arrow means "imports from". The arrows show the rules: the API calls services, services call repositories, and only the `claude` folder talks to Anthropic.

```mermaid
flowchart TB
    api[api<br/>routes, deps, main]
    agents[agents<br/>tools, farm agent, schemas]
    services[services<br/>business rules]
    documents[documents<br/>upload checks, schemas]
    repositories[repositories<br/>queries]
    db[db<br/>tables, session]
    domain[domain<br/>pure models]
    claude[claude<br/>the only Anthropic client]
    config[config<br/>settings]

    api --> services
    api --> repositories
    api --> db
    api --> agents
    api --> documents
    api --> claude
    api --> domain
    agents --> services
    agents --> claude
    agents --> config
    services --> repositories
    services --> domain
    services --> claude
    services --> documents
    services --> agents
    documents -->|errors| services
    repositories --> db
    repositories --> domain
    db --> config
    claude --> config

    classDef entry fill:#e3f2fd,stroke:#1565c0,color:#000
    classDef core fill:#c8e6c9,stroke:#2e7d32,color:#000
    classDef leaf fill:#f5f5f5,stroke:#9e9e9e,color:#000
    class api entry
    class services,agents,documents core
    class domain,config,db,claude,repositories leaf
```

**Reading the diagram**
- **Entry:** `api` is the only folder that knows about HTTP. It contains no business rules.
- **Core:** `services` holds the rules. `agents` and `documents` sit beside it.
- **Leaves:** `domain` has no dependencies. `config` and `claude` depend only on settings.

**Two links to tidy**
- `services` and `agents` import each other: the recommendation service uses the agent's output schema, and the agent tools use the services. The fix is to move the shared schema into `domain`.
- `documents` and `services` import each other: upload checks use the shared error types. The fix is the same: move the error types into `domain`.

Checked against the imports in the code at Phase 7.

## 10. Key decisions

| Decision | Choice | Where recorded |
|---|---|---|
| Language and SDK | Python 3.11+, official `anthropic` SDK | `CLAUDE.md` |
| Database | PostgreSQL 18 in Podman, port 5433 | Phase 2 in `docs/phases.md` |
| Schema changes | Alembic migrations | Phase 2 in `docs/phases.md` |
| Frontend | React + TypeScript + Vite | `docs/phases.md` (Phase 11) |
| Default model | Haiku 5.5 at runtime, Sonnet 5.5 for orchestration | `CLAUDE.md` |
