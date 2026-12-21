# AGRIFLOW-AI Architecture

> Living document. Updated at the end of every phase. Last updated: **Phase 9.5 (batch answers in the database, done)**, updated on 19 December 2026 after Phase 10 (done, with simulated data).
> Legend: green = built, grey dashed = planned.

## 1. What the system does

AGRIFLOW-AI helps farmers and agronomists manage farms, fields and crops. Later it adds AI features: an agronomist chat, risk alerts, and recommendations built on Claude.

## 2. Big picture

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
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

Built so far: the database, the domain, the repositories, the services, the API, the Claude layer (with streaming), and the React screens through Phase 10. Phase 18 turns the UI into the full app with login and security.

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
| Knowledge | `src/agriflow/knowledge/` | Passages with page numbers, and response shapes for answers | Keeps page numbers so citations work |
| Embeddings | `src/agriflow/embeddings/` | The only Voyage AI client | Same model for documents and questions |
| UI | `frontend/` | React screens (minimal chat in Phase 5) | Never calls Anthropic directly |

## 4. Data model (built in Phase 2)

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
erDiagram
    FARM ||--o{ FIELD : has
    FIELD ||--o{ CROP : grows
    FIELD ||--o{ BATCH_ANSWER : answered_in_batch

    FARM {
        uuid id PK
        string name
        string region
        float latitude "optional, for weather"
        float longitude "optional, for weather"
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
    BATCH_ANSWER {
        uuid id PK
        uuid field_id FK
        string batch_id
        string status
        text field_context
        text summary
        jsonb actions
        float cost_usd
    }
```

Deleting a farm deletes its fields and crops (cascade). A field's area is in hectares. A crop's harvest date can't come before its sowing date.

Later tables (weather, soil readings, irrigation, yield, disease, alerts) attach to a Field. They are added in later phases.

## 5. Where things run (your laptop)

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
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
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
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
- Login tokens will live in httpOnly cookies, not `localStorage` (Phase 18).
- Every Claude call sets `max_tokens`, logs token usage, and uses the default model `claude-haiku-5-5`.
- Tests run offline or against the Podman test database. They never call Claude.

## 8. Tool-use loop (Phase 6)

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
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
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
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
    batch[batch<br/>nightly job: submit and collect]
    mcp_server[mcp_server<br/>read-only tools for MCP clients]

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
    batch --> services
    batch --> claude
    batch --> db
    batch --> config
    mcp_server --> services
    mcp_server --> repositories
    mcp_server --> db
    mcp_server --> domain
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

## 10. Feature flows: where Claude is used

Each diagram shows the complete path of one feature, from the screen to the answer. Steps that call Claude are shaded purple. Steps without a purple box are our own code, which checks, reads data or formats the result.

### 10.0 Where each answer comes from

Every answer is written by Claude, but the material Claude works from depends on the screen. There are three sources:

- **General knowledge:** what Claude learned in training. It is always part of the answer, and it is never cited.
- **Farm data:** your farms, fields and crops from PostgreSQL. It reaches Claude either as text in the instructions, or through tools the model calls.
- **Documents:** the material you upload. There are two ways Claude reads them.
  - **Retrieval (RAG, Phase 8):** the document is split into passages, which are searched for each question. Only the closest passages reach Claude. Used by the knowledge base and the Assistant's `search_knowledge` tool.
  - **Direct input (Phase 7):** the whole file goes to Claude with the question. Used by the soil report screen, where the document is sent as one piece, and the photo check, where the image is sent as one piece. Nothing is searched or stored.

| Screen | General knowledge | Farm data | Documents | Citations |
|---|---|---|---|---|
| Chat | Yes, most of the answer | Only if a farm is selected, as text | No | None |
| Fields (recommendation) | Yes | Yes, as text for one field. The saved batch answer is read from the database and calls no Claude | No | None |
| Assistant | Yes | Yes, through tools | Yes, through retrieval, when it searches the knowledge base | Document and page, from the search |
| Soil report | Only for interpretation | No | Yes, the whole PDF, direct input | Page numbers from the PDF text layer |
| Photo check | Yes, for identifying the problem | Field name and crops, as text | No | None |

Two things to keep in mind:
- Only the Assistant uses retrieval, so only its document answers come from a search that could miss a passage. The soil report reads the full document, so a question can't miss a passage, but it works only with one document at a time.
- General knowledge is never cited. An answer's source is clear only when it came from a document or from the database.

### 10.1 Field recommendation (Fields screen)

Claude is called once, and its reply must match the `FieldRecommendation` format. The screen also shows the newest saved nightly-batch answer for the field (section 14.4). That read calls no Claude.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    user([Farmer clicks Get recommendation]) --> ui[Fields screen]
    ui -->|POST recommendation for a field| route[API route]
    route --> svc[RecommendationService]
    svc --> db[(Read the field and its crops<br/>from PostgreSQL)]
    db --> prompt[Build the text: name, area, soil, crops<br/>plus agronomist rules and task]
    prompt --> claude{{Claude Haiku 5.5<br/>writes the recommendation<br/>in the required format}}
    claude --> check[Check the reply against FieldRecommendation]
    check -->|cut short or wrong shape| err[502: please try again]
    check -->|valid| out[JSON response]
    out --> show[Show summary, urgency, actions, missing data]

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class claude claude
```

| Step | Who does it |
|---|---|
| Read the field and crops | Our code, from PostgreSQL |
| Choose what to say and what is missing | Claude |
| Check the format and the completeness of the reply | Our code |

### 10.2 Soil report question (Soil report screen)

Claude reads the PDF itself, and its answer carries page citations. Hidden thinking is off, because on long reports it used the whole output budget.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    user([Farmer uploads a PDF and asks a question]) --> ui[Soil report screen]
    ui -->|multipart upload and question| route[API route]
    route --> check[Check the PDF header and size]
    check -->|not a PDF or too large| err1[422: upload a PDF]
    check -->|valid| send[Send the PDF as a document block<br/>with citations on, thinking off, low effort]
    send --> claude{{Claude Haiku 5.5<br/>reads the report pages<br/>and answers with page citations}}
    claude -->|output limit reached| err2[502: ask about one field at a time]
    claude -->|complete answer| collect[Collect the text and the page citations]
    collect --> out[SoilReportAnswer]
    out --> show[Show the answer and quoted sources with pages]

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class claude claude
```

| Step | Who does it |
|---|---|
| Check the PDF and its size | Our code, before Claude sees it |
| Find the figures and answer the question | Claude |
| Attach page numbers to quoted passages | Claude, returned by the citations feature |
| Collect and format the result | Our code |

### 10.3 Crop photo check (Photo check screen)

Claude looks at the photo and returns a structured assessment. It doesn't return locations or counts, and the result is framed as a starting point for an expert.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    user([Farmer uploads a crop photo]) --> ui[Photo check screen]
    ui -->|multipart upload, optional field| route[API route]
    route --> check[Check the file signature and size<br/>JPEG, PNG or WebP, up to 5 MB]
    check -->|not an image or too large| err1[422: upload a JPEG, PNG or WebP]
    check -->|valid| shrink[Shrink the photo if its longest side is over 1024 pixels]
    shrink --> ctx[Optional: read the field and its crops<br/>from PostgreSQL]
    ctx --> build[Build the request: image block,<br/>field context, diagnosis instructions]
    build --> claude{{Claude Haiku 5.5 vision<br/>describes the photo and gives<br/>likely issues and next steps}}
    claude --> check2[Check the reply against DiagnosisAssessment]
    check2 -->|cut short or wrong shape| err2[502: please try again]
    check2 -->|valid| out[JSON response]
    out --> show[Show summary, issues, steps,<br/>what the photo cannot show, expert notice]

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class claude claude
```

| Step | Who does it |
|---|---|
| Check that the file is a real image and not too large | Our code |
| Look at the photo and name what is visible | Claude |
| Decide whether an expert should look | Claude, following our instructions |
| Validate the reply | Our code |

### 10.4 Farm assistant (Assistant screen)

The search tool is offered to Claude only when the knowledge base holds at least one document. With an empty knowledge base, a question takes one round instead of two. When no passage matches, the assistant says so and labels its answer as general knowledge.

Claude can call the read-only tools listed in section 11 in a loop, including the soil, weather and irrigation tools. When code execution is on, Claude can also run short Python for calculations. Each tool call is checked by our code before it runs, and the loop stops after five rounds.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    user([Farmer asks a question]) --> ui[Assistant screen]
    ui -->|POST question and optional farm| route[API route]
    route --> agent[FarmAgent starts the loop]
    agent --> claude{{Claude Haiku 5.5<br/>with the read-only tools available}}
    claude -->|end_turn: final answer| out[AgentAnswer: text and tools used]
    claude -->|refusal or length limit| safe[Safe message shown]
    claude -->|tool_use: asks for data| validate[Check the tool name and input]
    validate -->|invalid| errres[Error result sent back to Claude]
    validate -->|valid| run[Run the read-only service call<br/>on PostgreSQL]
    run --> result[Send the tool result back to Claude]
    errres --> limit
    result --> limit{Rounds left?}
    limit -->|yes| claude
    limit -->|no| stop[Stop: tool limit message]
    out --> show[Show the answer and the tools used]
    safe --> show
    stop --> show

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class claude claude
```

| Step | Who does it |
|---|---|
| Decide what to look up and how to answer | Claude |
| Check each tool call and run it | Our code |
| Read the data | Our code, from PostgreSQL |
| Count rounds and stop at the limit | Our code |

### 10.5 Knowledge base question (RAG, Phase 8)

Two outside services take part: Voyage AI turns text into numbers for search, and Claude writes the answer from the passages found. Our code decides which passages are relevant enough, and refuses when none are.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    user([Farmer asks a question]) --> ui[Knowledge screen]
    ui -->|POST question| route[API route]
    route --> embed_q[Embed the question<br/>Voyage AI, query type]
    embed_q --> search[Vector search in PostgreSQL<br/>closest four passages with an index]
    search --> threshold{Similar enough?<br/>min similarity}
    threshold -->|no passage| refuse[Answer: not in the knowledge base<br/>no model call]
    threshold -->|yes| claude{{Claude Haiku 5.5<br/>answers from the passages only<br/>and names the passage numbers}}
    claude --> out[KnowledgeAnswer with sources:<br/>document, page, quoted text]
    refuse --> show[Show answer and sources]
    out --> show

    subgraph ingest[Adding a document, done once]
        pdf([PDF upload]) --> read[Read the text layer page by page]
        read --> cut[Cut into passages of about 900 characters<br/>keep the page number]
        cut --> embed_d[Embed each passage<br/>Voyage AI, document type]
        embed_d --> store[(Store text and vector<br/>in PostgreSQL)]
    end

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    classDef voyage fill:#e0f2f1,stroke:#00695c,color:#000
    class claude claude
    class embed_q,embed_d voyage
```

| Step | Who does it |
|---|---|
| Read and cut the document into passages | Our code |
| Turn text into vectors for search | Voyage AI (`voyage-4`) |
| Find the closest passages | PostgreSQL with pgvector |
| Decide that nothing relevant was found | Our code, using the threshold |
| Write the answer from the passages | Claude |
| Attach the document and page to each source | Our code |

## 11. The agents folder

`src/agriflow/agents/` holds what Claude needs to act: the tools it may call, the loop that runs them, and the shapes its answers must take.

| File | Job |
|---|---|
| `schemas.py` | The output shapes: `AgentAnswer` and `FieldRecommendation` |
| `tools.py` | The four tool definitions Claude sees, and the `ToolExecutor` that runs them safely |
| `farm_agent.py` | The `FarmAgent` loop: ask Claude, run tools, stop at a limit |
| `__init__.py` | A one-line package description |

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    route[api/routes/agent.py<br/>POST /agent/ask] -->|question and optional farm| loop[farm_agent.py<br/>FarmAgent loop]
    loop -->|tool list and messages| claude{{Claude via claude/client.py<br/>create_message}}
    claude -->|asks for a tool| exec[tools.py<br/>ToolExecutor checks and runs it]
    exec -->|read-only calls| svc[services: farm, field, crop]
    exec -->|JSON result or error| loop
    loop -->|AgentAnswer| route

    recsvc[services/recommendation_service.py] -->|format for one field| claude2{{Claude via parse_structured}}

    loop -.-> schemas[schemas.py<br/>AgentAnswer and FieldRecommendation]
    recsvc -.-> schemas

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class claude,claude2 claude
```

The dotted lines show that both the loop and the recommendation service use the shapes in `schemas.py`. The recommendation service uses `FieldRecommendation`, which is why `services` imports from `agents`. That's the link we plan to move in the tidy-up.

### What the schemas take in and give out

**`AgentAnswer`** is what the farm assistant returns.

| Field | Type | Meaning | Where the value comes from |
|---|---|---|---|
| `text` | string | The answer shown to the farmer | Claude's final text, or a safe message on refusal or limit |
| `tools_used` | list of strings | Names of the tools called, in order | Recorded by the loop each time it runs a tool |
| `stop_reason` | string | Why the loop ended: `end_turn`, `refusal`, `max_tokens` or `tool_limit` | Claude's stop reason, or our round limit |

**`FieldRecommendation`** is the structured answer for one field.

| Field | Type | Meaning | Where the value comes from |
|---|---|---|---|
| `summary` | string | One or two sentences the farmer can act on | Claude's reply |
| `urgency` | low, medium or high | How soon to act | Claude's reply |
| `actions` | list of strings | Up to five concrete actions | Claude's reply |
| `confidence` | low, medium or high | How sure the advice is | Claude's reply |
| `data_gaps` | list of strings | Data that was missing and would change the advice | Claude's reply |

The input is the field's name, area and soil type, plus its crops and their dates, written as text. The reply is checked against this model. If it doesn't match, the user gets a clear error rather than a partial answer.

### What the tools take in and give out

Claude sees each tool's name, description and input rules, and the executor runs it.

| Tool | Input Claude gives | Output returned to Claude |
|---|---|---|
| `list_farms` | nothing | a list of farms (id, name, region) |
| `get_farm` | `farm_id` (UUID) | one farm |
| `list_fields` | `farm_id` (UUID) | the farm's fields (name, area, soil type) |
| `list_crops` | `field_id` (UUID) | the field's crops (name, dates) |
| `get_soil_moisture` | `field_id`, `days` (1 to 30) | latest, min, max, mean and daily means of soil moisture, with the source (`simulated` or sensor) |
| `get_soil_temperature` | `field_id`, `days` (1 to 30) | the same summary for soil temperature at 30 cm, in degrees Celsius |
| `get_soil_moisture_forecast` | `field_id`, `hours` (1 to 72) | a forecast for the next hours, and a reliability check against the last 7 days |
| `get_weather` | `farm_id`, `days` (1 to 30) | total rain, temperature range, mean humidity and daily rain |
| `get_irrigation` | `field_id`, `days` (1 to 30) | how many times the field was watered, the total in mm, and the latest events |
| code execution (Anthropic server tool) | nothing: Claude writes the code | the computed result, shown in the answer; runs inside Anthropic's response, not in our code |
| `search_knowledge` | `question` (text) | passages from the knowledge base, with document, page and similarity |

The executor checks each input before running it. An unknown tool, an extra field, a bad UUID or a missing item returns an error result, and Claude is told the call failed. Results are capped at 20 items.

Sources: `src/agriflow/agents/schemas.py`, `src/agriflow/agents/tools.py`, `src/agriflow/agents/farm_agent.py`.

## 12. Claude tooling in the app

All Claude calls go through one layer, `src/agriflow/claude/client.py`. Each feature uses one of its functions, and the layer applies the shared rules: the model and token limits from settings, usage logging, and mock mode for tests.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    chat[Chat route] --> stream[stream_reply<br/>streaming text]
    agent[Farm assistant loop] --> create[create_message<br/>with tool list]
    rec[Field recommendation] --> parse[parse_structured<br/>validated JSON]
    photo[Photo check] --> parse
    soil[Soil report question] --> doc[ask_with_document<br/>PDF with citations]

    stream --> api{{Anthropic Messages API<br/>Haiku 5.5 by default}}
    create --> api
    parse --> api
    doc --> api

    settings[config.py<br/>model, token limits,<br/>mock switch] -.-> api
    api --> log[log_usage<br/>tokens and estimated cost]
    mock[mock.py<br/>offline replies] -.->|when mock mode is on| stream
    mock -.-> create
    mock -.-> parse
    mock -.-> doc

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class api claude
```

| Tooling | Used for | Function | Status |
|---|---|---|---|
| Messages API, single reply | First call, and the tool loop | `create_message` | In use |
| Streaming | Chat, word by word | `stream_reply` | In use |
| Structured outputs with Pydantic | Field recommendation, photo check | `parse_structured` | In use |
| Tool use with strict schemas | Farm assistant, ten read-only tools | `create_message` with tools | In use |
| Vision, image input | Photo check | `parse_structured` with an image block | In use |
| PDF input with citations | Soil report questions | `ask_with_document` | In use |
| Thinking and effort controls | Document answers: thinking off, low effort | `ask_with_document` | In use |
| Output limits per feature | Chat 512, structured 1500, documents 1500 | settings | In use |
| Usage and cost logging | Every call | `log_usage` | In use |
| Mock mode | Tests and layout checks, no credits | `mock.py` | In use |
| Prompt caching | Instructions, tool list and soil report document | in use | Phase 9 |
| Token counting | Checking a photo's size before and after shrinking | in use | Phase 9 |
| Effort settings | Low effort with thinking off for chat, structured answers, documents, passages and tools | in use | Phase 9 |
| Message Batches | Nightly field recommendations at half the price | in use | Phase 9 |
| Files API | Upload a report once and reuse it | not yet | Phase 9 |
| Memory tool | Per-farm preferences | not yet | Phase 13 |
| MCP server | Farm, reading and weather data for Claude Desktop | in use (read-only) | Phase 11 |
| Code execution tool | Statistics over readings | in use, on by default | Phase 10 |
| Web search tool | Current advice | not yet | Phase 10 or later |
| Claude Code setup | `CLAUDE.md` and project skills | in use | Hooks and subagents: Phase 9 |

The read-only tools in the farm assistant are described in section 11.

## 13. Implementation files: tooling and RAG

Where each part of the Claude tooling and the RAG pipeline lives. Links are relative to this file.

### 13.1 Claude tooling

| Area | File | What it holds |
|---|---|---|
| Claude calls | [claude/client.py](../src/agriflow/claude/client.py) | `create_message` (tool loop), `stream_reply` (chat), `parse_structured` (recommendations, photo checks), `ask_with_document` (soil report), `ask_with_passages` (knowledge answers), usage logging |
| Mock replies | [claude/mock.py](../src/agriflow/claude/mock.py) | Offline replies for tests, with no credits spent |
| Settings | [config.py](../src/agriflow/config.py) | Model names, output limits per feature, mock switch, embedding settings |
| Tool definitions and executor | [agents/tools.py](../src/agriflow/agents/tools.py) | Five read-only tools, with validated input and error results |
| Tool-use loop | [agents/farm_agent.py](../src/agriflow/agents/farm_agent.py) | Bounded loop: ask Claude, run tools, stop at a limit or refusal |
| Output shapes | [agents/schemas.py](../src/agriflow/agents/schemas.py) | `FieldRecommendation` and `AgentAnswer` |
| Chat | [services/chat_service.py](../src/agriflow/services/chat_service.py) | Chat prompt, farm context, history trimming |
| Recommendations | [services/recommendation_service.py](../src/agriflow/services/recommendation_service.py) | Field recommendation with a validated structure |
| Crop photo check | [services/diagnosis_service.py](../src/agriflow/services/diagnosis_service.py) | Image sent to Claude vision, structured result |
| Soil report | [services/soil_report_service.py](../src/agriflow/services/soil_report_service.py) | Whole PDF sent to Claude, answer with page citations |
| Upload checks | [documents/validation.py](../src/agriflow/documents/validation.py), [documents/schemas.py](../src/agriflow/documents/schemas.py) | Checks by file content, and the diagnosis and report shapes |
| Routes | [api/routes/chat.py](../src/agriflow/api/routes/chat.py), [api/routes/agent.py](../src/agriflow/api/routes/agent.py), [api/routes/documents.py](../src/agriflow/api/routes/documents.py) | HTTP endpoints for chat, assistant, recommendations, photo and soil report |
| Nightly batch | [batch/recommendations.py](../src/agriflow/batch/recommendations.py), [batch/__main__.py](../src/agriflow/batch/__main__.py) | Builds one request per field, submits the batch, records each answer in `batch_answers` |
| Batch answers | [services/batch_answer_service.py](../src/agriflow/services/batch_answer_service.py), [repositories/batch_answer_repository.py](../src/agriflow/repositories/batch_answer_repository.py), [domain/batch_answer.py](../src/agriflow/domain/batch_answer.py) | Stores each answer with the text sent and the cost; serves the latest one per field with a stale flag |
| Token counting | [claude/client.py](../src/agriflow/claude/client.py) (`count_input_tokens`) | Counts input tokens without a reply |
| Photo preparation | [documents/validation.py](../src/agriflow/documents/validation.py) (`prepare_image`) | Shrinks large photos before sending |
| Project rules | [CLAUDE.md](../CLAUDE.md), [.claude/skills/claude-feature/SKILL.md](../.claude/skills/claude-feature/SKILL.md) | Rules for Claude Code, and the skill for adding Claude features |

### 13.2 RAG (knowledge base)

| Area | File | What it holds |
|---|---|---|
| Chunking | [knowledge/chunking.py](../src/agriflow/knowledge/chunking.py) | Reads PDF text page by page, splits it into passages that keep their page numbers |
| Embeddings | [embeddings/voyage.py](../src/agriflow/embeddings/voyage.py) | Voyage `voyage-4` embeddings for documents and questions, with a mock |
| Storage | [db/models.py](../src/agriflow/db/models.py) | `KnowledgeChunkRow`: text, page, vector column and HNSW index |
| Migration | [migrations/versions/20261115_797b23dc4862_add_knowledge_chunks_with_pgvector.py](../migrations/versions/20261115_797b23dc4862_add_knowledge_chunks_with_pgvector.py) | Enables pgvector and creates the table |
| Vector search | [repositories/knowledge_repository.py](../src/agriflow/repositories/knowledge_repository.py) | Cosine-distance search and document listing |
| Search and answers | [services/knowledge_service.py](../src/agriflow/services/knowledge_service.py) | Add a document, search with the threshold, answer from passages or refuse |
| Domain and response shapes | [domain/knowledge.py](../src/agriflow/domain/knowledge.py), [knowledge/schemas.py](../src/agriflow/knowledge/schemas.py) | Search hits, document summaries, answers with sources |
| Assistant search tool | [agents/tools.py](../src/agriflow/agents/tools.py) (`search_knowledge`) | Lets the farm assistant search the knowledge base |
| Routes | [api/routes/knowledge.py](../src/agriflow/api/routes/knowledge.py) | Upload, list and ask endpoints |
| Tests | [tests/test_knowledge.py](../tests/test_knowledge.py) | Chunking, embeddings, search, refusal, routes, Claude request shape |

## 14. Evaluation, cost and the gate (Phase 9)

How a change to the app is measured before it's accepted. Every Claude call is recorded with its tokens and cost. The evaluation set runs the real features against fixed questions and expected facts, and the gate rejects any change that makes a passing case fail.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    cases[(evals/cases.json<br/>questions and expected facts)] --> runner[evals/runner.py<br/>runs each case]
    fixtures[(evals/fixtures<br/>known soil report)] --> runner
    runner --> services[Real services<br/>chat, assistant, knowledge, soil report]
    services --> claude{{Claude API<br/>cached instructions, tools<br/>and documents}}
    claude --> usage[claude/client.py<br/>usage recorded per call:<br/>tokens, cache reads and writes, cost]
    usage --> capture[capture_usage<br/>collects the calls for one case]
    services --> answer[Answer text, pages, tools used]
    answer --> scoring[evals/scoring.py<br/>rule checks: facts, pages,<br/>tools, refusals]
    capture --> summary[Results file per run<br/>evals/results, not committed]
    scoring --> summary
    summary --> gate{evals/gate.py<br/>every baseline case<br/>still passes?}
    baseline[(evals/baseline.json<br/>committed reference)] --> gate
    gate -->|yes| accept[Change may be merged]
    gate -->|no| reject[Change rejected:<br/>case, and why]

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class claude claude
```

| Part | File | What it does |
|---|---|---|
| Cases | [evals/cases.json](../evals/cases.json) | 21 fixed questions with expected facts and rules |
| Fixture | [evals/fixtures/soil_report_fixture.pdf](../evals/fixtures/soil_report_fixture.pdf) | A soil report with known values, so expected answers are exact |
| Runner | [evals/runner.py](../evals/runner.py) | Runs the cases against the real services, records cost per case, writes results |
| Scoring | [evals/scoring.py](../evals/scoring.py) | Rule-based checks, free and repeatable |
| Gate | [evals/gate.py](../evals/gate.py) | Compares a run with the baseline and rejects regressions |
| Baseline | [evals/baseline.json](../evals/baseline.json) | Case ids that passed in the last accepted run, committed to Git |
| Usage capture | [claude/client.py](../src/agriflow/claude/client.py) | Records each call's tokens and cost, and the capture block |
| Tests | [tests/test_evals.py](../tests/test_evals.py), [tests/test_gate.py](../tests/test_gate.py), [tests/test_caching.py](../tests/test_caching.py) | Check the cases, scoring, gate and cost rules, without calling Claude |

The results files stay on your computer, and only the baseline is committed. A run's score is the reference for the next change, so record it in the phase notes when a baseline changes.

---

### 14.1 How the files in evals/ connect

The diagram above shows the evaluation flow. This one shows how the files in `evals/` depend on each other, including the fixture scripts and the two JSON files. Setup runs once; the evaluation run is repeated for each change.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart LR
    PF["pdf_fixture.py<br/>builds the PDF from known text"]
    FX[("fixtures/soil_report_fixture.pdf")]
    LF["load_fixtures.py<br/>seeds Green Valley, its fields and crop, Wheat facts"]
    DB[("PostgreSQL")]
    CASES[("cases.json<br/>questions and rules")]
    RUN["runner.py<br/>needs --live"]
    SVC["Chat, Assistant, Knowledge and Soil report services"]
    SCORE["scoring.py<br/>plain text checks"]
    RES[("results/run-*.json<br/>not committed")]
    BASE[("baseline.json<br/>committed reference")]
    GATE["gate.py<br/>baseline cases still passing?"]
    DECIDE{"Gate passed?"}

    PF -->|"setup, once"| FX
    LF -->|"setup, once"| DB
    CASES --> RUN
    FX -->|"soil report cases"| RUN
    DB -->|"Green Valley and Wheat facts"| RUN
    RUN --> SVC
    SVC -->|"answer"| SCORE
    SCORE --> RES
    RES --> GATE
    BASE --> GATE
    GATE --> DECIDE
    RUN -. "--update-baseline writes" .-> BASE
```

| File | Role in the flow |
|---|---|
| `pdf_fixture.py` | Builds the soil report PDF from known text. Used once, to create the fixture. |
| `fixtures/` | Holds the PDF. Soil report cases read it on every run. |
| `load_fixtures.py` | Writes the Green Valley farm, its fields and crop, and the Wheat facts document into the database. It skips what is already there, so running it twice changes nothing. |
| `cases.json` | The questions and their rules. Every run reads it. |
| `runner.py` | Runs the cases through the real services and collects each case's score and cost. Refuses to run without `--live`. |
| `scoring.py` | Checks one answer against one case's rules. |
| `results/` | One file per run, with each case's result and the run's cost. Git ignores it. |
| `baseline.json` | The case ids that passed in the last accepted run. Only `--update-baseline` rewrites it. |
| `gate.py` | Compares the run with the baseline and lists any case that now fails. |

### 14.3 Nightly field recommendations as a batch

A batch sends many requests at once, at half the normal price, and returns the results later, in any order. So the job has two steps: submit once a night, and collect the results after the batch has ended. Every result is checked against the same recommendation format the live call uses.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    trigger([Nightly run: python -m agriflow.batch submit]) --> fields[(Every field in the database)]
    fields --> build[One request per field<br/>custom_id is the field id<br/>output format: the recommendation schema]
    build --> submit{{Claude Message Batches API<br/>half the normal price}}
    submit --> remember[Remember the batch id<br/>in batch_answers]
    submit --> pending[One pending row per field<br/>batch_answers, with the text sent]

    later([Later: python -m agriflow.batch collect]) --> status{Ended?}
    remember --> later
    status -->|no| wait[Report progress, try again later]
    status -->|yes| results[Read the results<br/>matched by field id]
    results --> check{Matches the recommendation format?}
    check -->|yes| save[Finish the row as saved<br/>batch_answers]
    check -->|no| record[Finish the row as failed<br/>with the error]
    results --> cost[Log the cost, and store tokens and cost on the row]

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    classDef ok fill:#c8e6c9,stroke:#2e7d32,color:#000
    classDef bad fill:#ffcdd2,stroke:#c62828,color:#000
    class submit claude
    class save ok
    class record bad
```

| Step | Who does it |
|---|---|
| Choose the fields and write each request | Our code, through the recommendation service |
| Process the requests at the batch price | Claude Message Batches API |
| Match each result to its field | Our code, by `custom_id` |
| Check each result against the schema | Our code |
| Log the cost at half price | Our code, in `log_usage` with the batch discount |
| Store the answer, its cost and the text sent | Our code, in `batch_answers` |

**How you know it has ended.** Claude does not notify you. `collect` prints `status: in_progress` until the batch ends. Run it again, or check the Batches page in the Console. Running `collect` while the batch is still running changes nothing.

**Verified live (before Phase 9.5):** a one-field batch was submitted, ended, and saved a valid recommendation. Confirm the batch charge on the Console Usage page.

Section 14.4 describes where the answers are stored now.

---

### 14.4 Batch answers in the database (Phase 9.5)

Each field's answer from the nightly batch is one row in `batch_answers`. A row is written as `pending` when the batch is submitted, with the exact text sent to Claude. It becomes `saved` (with the answer, tokens and cost) or `failed` (with the reason) when `collect` reads the result. The database is the only copy; the batch writes no per-field files.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    subgraph batch[Nightly batch]
        sub[submit] --> pend[(batch_answers<br/>status pending)]
        col[collect] --> fin[(batch_answers<br/>status saved or failed)]
    end
    subgraph read[Fields screen]
        screen[Fields screen] -->|GET batch-answer| route2[API route]
        route2 --> svc2[BatchAnswerService]
        svc2 --> repo2[BatchAnswerRepository]
        repo2 -->|newest saved row| fin
        svc2 --> ctx[Field details now<br/>RecommendationService]
        ctx --> stale{Same text as<br/>when it was sent?}
        stale -->|yes| fresh[Show as current]
        stale -->|no| changed[Show with the changed flag]
    end
    pend --> fin

    classDef store fill:#e6f1fb,stroke:#185fa5,color:#000
    class pend,fin store
```

| Column | Meaning |
|---|---|
| `field_id`, `batch_id` | The field and the batch. One row per pair. |
| `status` | `pending`, `saved` or `failed` |
| `submitted_at`, `saved_at` | When the batch was sent, and when the result was stored |
| `model` | The model the batch used |
| `field_context` | The exact text sent for this field, so the answer can be traced to its input |
| `summary`, `urgency`, `confidence`, `actions`, `data_gaps` | The answer, when saved |
| `error` | The reason, when failed |
| `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `cost_usd` | Usage and cost at batch price, for checking against the Console bill |

**When it appears.** The Fields screen requests the newest saved answer for each field when it loads, after you choose a farm. Pressing **Get recommendation** makes a separate live call and does not change the saved answer.

**Stale flag.** The screen shows the newest saved answer for a field. It is marked stale when the field's current text (name, area, soil, crops and dates) differs from `field_context`. The field has no timestamp of its own, so comparing the text is the check: it changes exactly when Claude would be sent something different.

**Only the newest saved answer is served.** Pending and failed rows are never shown. The live button still makes a fresh call and shows that answer separately.

**Collecting twice does nothing.** When every row is already finished, `collect` reports that the batch was already collected and saves nothing.

## 15. Key decisions

| Decision | Choice | Where recorded |
|---|---|---|
| Language and SDK | Python 3.11+, official `anthropic` SDK | `CLAUDE.md` |
| Database | PostgreSQL 18 in Podman, port 5433 | Phase 2 in `docs/phases.md` |
| Schema changes | Alembic migrations | Phase 2 in `docs/phases.md` |
| Frontend | React + TypeScript + Vite | Minimal chat from Phase 5, screens through Phase 10; full UI and login in Phase 18 (`docs/phases.md`) |
| Default model | Haiku 5.5 at runtime, Sonnet 5.5 for orchestration | `CLAUDE.md` |
| Batch answers | In the database (`batch_answers`), not in files; the database is the only copy | Phase 9.5 in `docs/phases.md`, section 14.4 |

---

## 16. Time-series storage and jobs (Phase 10)

Soil moisture, soil temperature, weather and irrigation readings are stored in TimescaleDB hypertables, inside the Podman PostgreSQL container. The migrations `3e8b1d6f0a24`, `c4a7e2f19b30` and `7d2a9e4c1b58` create them, and `scripts/seed_readings.py` loads simulated rows. Section 17 has the detailed diagrams. Only the database runs the scheduled jobs. Nothing in the Python code calls `run_job` or `compress_chunk`.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TD
    subgraph Source["Source code in this repo"]
        M["Migration 3e8b1d6f0a24"]
        S["scripts/seed_readings.py"]
        R["ReadingRepository add_soil and add_weather"]
    end

    subgraph Podman["Podman VM: agriflow-db container, PostgreSQL 18 with TimescaleDB 2.32.2"]
        T["Plain tables soil_moisture_readings and weather_readings"]
        H["create_hypertable on observed_at, 7-day chunk interval"]
        P["Policies stored as jobs: 1004 and 1006 compression, 1005 and 1007 retention"]
        INS["INSERT ... ON CONFLICT DO NOTHING"]
        C["New chunk table _hyper_N_M_chunk for the 7-day window"]
        BG["Background workers: launcher and scheduler"]
        CJ["policy_compression every 12 hours"]
        RJ["policy_retention every 1 day"]
        CMP["Chunks ending more than 7 days ago: compressed"]
        DEL["Chunks older than 2 years: dropped"]
    end

    subgraph Mac["Your Mac"]
        PG["pgAdmin or psql at 127.0.0.1:5433"]
        MAN["Manual CALL run_job by job ID"]
    end

    M --> T --> H --> P
    S --> R --> INS --> C
    P --> BG
    BG --> CJ --> CMP
    BG --> RJ --> DEL
    MAN -.-> CJ
    PG -.->|"reads chunks and jobs views"| C
```

**How to read it**

- **Setup:** the migration creates the tables, makes them hypertables, and registers the compression and retention policies as jobs.
- **Writes:** an insert into a week with no chunk creates the chunk. Only inserts create chunks.
- **Jobs:** the background workers run compression and retention on schedule. They don't add rows.
- **Inspecting:** `timescaledb_information.chunks`, `timescaledb_information.jobs` and `pg_stat_activity` show chunks, jobs and workers.

**Verified:** 1,440 soil and 1,440 weather rows across 10 chunks each. Eight chunks per table are compressed after a manual `run_job`. The retention job ran on schedule and succeeded, and dropped nothing, because no chunk is older than 2 years.

## 17. Phase 10 architecture in detail

This section covers everything Phase 10 adds: the four reading tables, the daily aggregate, the forecast, the import path, the Assistant tools, code execution and the evaluation gate. Each diagram shows one part. Status: built unless marked planned.

### 17.1 Components and how they connect

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart LR
    subgraph Screens["React app"]
        AS["Assistant screen"]
        CS["Chat screen"]
        FS["Fields screen"]
        RDS["Readings screen"]
    end

    subgraph API["FastAPI routes"]
        AG["POST /agent/ask"]
        CH["POST /chat/stream"]
        RC["POST /fields/id/recommendation"]
        BA["GET /fields/id/batch-answer (no Claude call)"]
        RDR["GET readings routes: soil moisture, daily, forecast, scorecard, irrigation, weather"]
    end

    subgraph Services["Services"]
        FA["FarmAgent loop"]
        CSV["ChatService"]
        RS["ReadingService summaries and forecast"]
        TE["ToolExecutor validates tool input"]
        RECS["RecommendationService"]
        BAS["BatchAnswerService: newest saved answer and stale flag"]
    end

    subgraph Pure["Pure Python, no Claude"]
        FC["forecasting: seasonal forecast and backtest"]
        SIM["forecasting: simulators"]
        IMP["imports: CSV parser and validation"]
    end

    subgraph Repos["Repositories"]
        RR["ReadingRepository"]
        FR["Farm and field repositories"]
    end

    subgraph DB["PostgreSQL 18 with TimescaleDB, in Podman"]
        HT["Hypertables: soil moisture, soil temperature, weather, irrigation"]
        AGG["Continuous aggregate soil_moisture_daily"]
    end

    subgraph Claude["Claude layer agriflow.claude"]
        CM["create_message: the only Anthropic call site"]
    end

    AS --> AG
    CS --> CH
    FS --> RC
    FS --> BA
    BA --> BAS
    BAS --> FR
    RDS --> RDR
    RDR --> RS
    AG --> FA
    CH --> CSV
    RC --> RECS
    FA --> TE
    FA --> CM
    TE --> RS
    RS --> FC
    RS --> RR
    IMP --> RR
    SIM --> RR
    RR --> HT
    RR --> AGG
    AGG -.->|"refreshed from"| HT
    RECS --> FR
    FR --> DB
    CM --> ANT[("Anthropic API")]
    FA -.->|"code_execution runs inside the response"| ANT

    classDef built fill:#c8e6c9,stroke:#2e7d32,color:#000
    classDef external fill:#e3f2fd,stroke:#1565c0,color:#000
    class AS,CS,FS,RDS,AG,CH,RC,BA,BAS,RDR,FA,CSV,RS,TE,RECS,FC,SIM,IMP,RR,FR,HT,AGG,CM built
    class ANT external
```

Every Claude call goes through `agriflow.claude.client`. The forecast and the summaries are computed in Python, and Claude only reads them and explains them.

### 17.2 Data model: the reading tables

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
erDiagram
    FARM ||--o{ FIELD : "has"
    FARM ||--o{ WEATHER_READINGS : "observed at"
    FIELD ||--o{ SOIL_MOISTURE_READINGS : "measured in"
    FIELD ||--o{ SOIL_TEMPERATURE_READINGS : "measured in"
    FIELD ||--o{ IRRIGATION_EVENTS : "watered"
    SOIL_MOISTURE_READINGS ||--o{ SOIL_MOISTURE_DAILY : "summarised into"

    FARM {
        uuid id PK
        string name
    }
    FIELD {
        uuid id PK
        uuid farm_id FK
        string name
        float area_ha
    }
    SOIL_MOISTURE_READINGS {
        uuid field_id PK
        int depth_cm PK
        timestamptz observed_at PK
        float moisture_pct
        string source
    }
    SOIL_TEMPERATURE_READINGS {
        uuid field_id PK
        int depth_cm PK
        timestamptz observed_at PK
        float temperature_c
        string source
    }
    WEATHER_READINGS {
        uuid farm_id PK
        timestamptz observed_at PK
        float temp_c
        float rain_mm
        float humidity_pct
        string source
    }
    IRRIGATION_EVENTS {
        uuid field_id PK
        timestamptz observed_at PK
        float applied_mm
        string source
    }
    SOIL_MOISTURE_DAILY {
        uuid field_id
        int depth_cm
        timestamptz day
        float mean_pct
        float min_pct
        float max_pct
        int readings
    }
```

The primary keys include `observed_at`, which TimescaleDB requires for a hypertable. The primary key is also what makes a second import of the same hour a no-op. `source` is `simulated` for generated rows, or a sensor id for real ones. `SOIL_MOISTURE_DAILY` is a view, not a table you write to.

### 17.3 Life of a reading inside TimescaleDB

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TD
    W["A row is inserted, for example 2026-12-05 06:00"] --> CHK{"A chunk exists for that 7-day window?"}
    CHK -->|"no"| NEW["TimescaleDB creates a chunk table in _timescaledb_internal"]
    CHK -->|"yes"| ADD["Row goes into the existing chunk"]
    NEW --> ADD
    ADD --> AGE{"Chunk older than 7 days?"}
    AGE -->|"no: still recent"| RAW["Stays uncompressed, fast to write"]
    AGE -->|"yes"| COMP["Compression policy: chunk stored column by column, grouped by field_id and depth_cm"]
    COMP --> OLD{"Older than 2 years?"}
    OLD -->|"yes"| DROP["Retention policy drops the whole chunk"]
    OLD -->|"no"| KEEP["Kept, still queryable"]

    subgraph Jobs["Background jobs, run by the database, not by Python"]
        J1["Compression policy: every 12 hours"]
        J2["Retention policy: every day"]
        J3["Aggregate refresh: every hour, last 30 days, skips the last hour"]
    end
    J1 -.-> COMP
    J2 -.-> DROP
    J3 -.->|"recomputes daily buckets"| AGGR["soil_moisture_daily"]

    Q["Query: SELECT ... WHERE observed_at >= since"] --> PRUNE["Planner skips chunks outside the window"]
    PRUNE --> READ["Compressed chunks are decompressed in memory for this query only"]
```

Only inserts create chunks, and only the jobs compress or drop them. The stored data on disk is not rewritten by a query. Filtering on `field_id` lets the planner skip whole compressed segments.

### 17.4 Writing readings: simulator, CSV import and sensors

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart LR
    subgraph Sources["Where readings come from"]
        SIM["scripts/seed_readings.py: simulated, deterministic per field"]
        CSVF["A CSV file from a sensor export"]
        SENS["Live sensor feed: planned, not built"]
    end

    subgraph Import["Validation, before any write"]
        HDR{"Header matches the kind exactly?"}
        ROWS["Each row: types, ranges, timezone present"]
        SRC{"source is 'simulated'?"}
        IDS{"Every field_id or farm_id exists?"}
        ALL{"Any row wrong?"}
    end

    subgraph Store["Repository writes"]
        INS["INSERT ... ON CONFLICT DO NOTHING ... RETURNING"]
        COUNT["Count of rows actually inserted"]
    end

    SIM --> INS
    CSVF --> HDR
    HDR -->|"no"| REJ["Reject: nothing stored"]
    HDR -->|"yes"| ROWS --> SRC
    SRC -->|"yes"| REJ
    SRC -->|"no"| IDS
    IDS -->|"no"| REJ
    IDS -->|"yes"| ALL
    ALL -->|"yes: list every bad line"| REJ
    ALL -->|"no"| INS --> COUNT
    SENS -.->|"same validation rules"| ROWS

    classDef planned fill:#f5f5f5,stroke:#9e9e9e,stroke-dasharray:5 5,color:#555
    class SENS planned
```

The import is all or nothing: one bad row stores nothing. Rows labelled `simulated` are refused, so test data cannot enter the real tables. A repeated import skips rows that already exist. `scripts/import_readings.py` runs this flow; `parse_csv` in `src/agriflow/imports/readings_csv.py` performs the validation.

### 17.5 Asking the Assistant a question about readings

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
sequenceDiagram
    autonumber
    participant U as User
    participant UI as Assistant screen
    participant API as POST /agent/ask
    participant AG as FarmAgent
    participant CL as create_message
    participant AN as Anthropic API
    participant TE as ToolExecutor
    participant RS as ReadingService
    participant DB as PostgreSQL

    U->>UI: "Average soil moisture on Plot A?"
    UI->>API: question and farm id
    API->>AG: answer(question)
    loop at most max_tool_rounds + 1 times
        AG->>CL: messages, tools (client tools + code_execution)
        CL->>AN: Messages API call, effort low, thinking off
        AN-->>CL: response with stop_reason
        alt stop_reason = tool_use
            CL-->>AG: tool_use blocks
            AG->>TE: run(name, input) after Pydantic validation
            TE->>RS: soil_moisture_summary(field_id, days)
            RS->>DB: SELECT readings in window
            DB-->>RS: rows
            RS-->>TE: summary with sources and daily means
            TE-->>AG: JSON result, is_error flag
            AG->>AG: append tool_result, next round
        else stop_reason = pause_turn
            CL-->>AG: server tool still running (code execution)
            AG->>AG: append turn unchanged, next round
        else stop_reason = end_turn
            CL-->>AG: final text
            AG-->>API: AgentAnswer(text, tools_used, stop_reason)
        end
    end
    API-->>UI: answer, with tools_used shown
    UI-->>U: answer, "simulated" stated when the source says so
```

Three rules hold along this path. A tool error goes back to Claude as an error result rather than stopping the loop. The round limit stops a runaway loop. A `refusal` stop returns a safe message. Server tools such as code execution run inside Anthropic's response, so the loop records them in `tools_used` without sending anything back.

### 17.6 Forecast: which parts are machine learning and which are language

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TD
    H["Last 60 days of soil moisture for one field, 30 cm, hourly"] --> OBS["List of Observation: time and value"]

    subgraph Model["forecasting/baseline.py: pure Python"]
        ANCH["Anchor on the latest reading"]
        SHAPE["Hour-of-day shape learned from history"]
        DRIFT["Daily drift: median change over 14 days, damped by 0.9 per hour"]
        FC["Forecast for the next 1 to 72 hours"]
        BT["Backtest: hold out the last 168 hours"]
        CMP["Compare: 'same as now' (naive) against seasonal model, mean absolute error"]
    end

    OBS --> ANCH --> FC
    OBS --> SHAPE --> FC
    DRIFT --> FC
    OBS --> BT --> CMP

    FC --> OUT["Tool result: forecast points, model name, sources"]
    CMP --> REL["Tool result: reliability check, naive and model error, beats naive yes or no"]
    OUT --> LLM["Claude explains it as an estimate, names the source, states the reliability"]
    REL --> LLM

    classDef ml fill:#c8e6c9,stroke:#2e7d32,color:#000
    classDef llm fill:#e3f2fd,stroke:#1565c0,color:#000
    class ANCH,SHAPE,DRIFT,FC,BT,CMP ml
    class LLM llm
```

The forecast is a classical model with no Claude involved. Claude reads the numbers, labels them as an estimate, and reports how well the model did on the last 7 days. The 24-hour test is the done-when criterion: the model beat the naive forecast on 124 of 200 fresh seeds (62%). The 168-hour horizon does not meet the same bar.

### 17.7 Evaluation gate for Phase 10 cases

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart LR
    CASES["evals/cases.json: 21 cases, including 3 statistics cases"] --> RUN["python -m evals --live"]
    RUN --> CTX["build_context: ReadingService on the real database"]
    CTX --> ASK["Each case asks the Assistant, with code_execution on"]
    ASK --> SCORE["Rule-based scoring: must_contain, must_contain_any, expect_tools"]
    SCORE --> RES["evals/results/run-*.json: answer, tools, cost per case"]
    RES --> GATE{"python -m evals --live --gate"}
    BASE["evals/baseline.json: 21 cases that must keep passing"] --> GATE
    GATE -->|"all baseline cases pass"| OK["GATE PASSED: merge allowed"]
    GATE -->|"any baseline case fails"| NO["GATE FAILED: fix before merging"]
    UPD["--update-baseline, then commit evals/baseline.json"] -.-> BASE
```

The gate checks only cases in the baseline, so a new case joins the gate only after `--update-baseline` is run and the file is committed. Each run records its cost, which is how the statistics cases were compared with code execution off and on.

### 17.8 Where it runs on the Mac

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart LR
    subgraph Mac["Your Mac (Apple silicon)"]
        APP["uvicorn, pytest, alembic, scripts, evals: Python 3.11+ in .venv"]
        PGA["pgAdmin or psql"]
        subgraph VM["Podman machine: libkrun VM"]
            subgraph CT["Container agriflow-db"]
                PG["PostgreSQL 18"]
                TS["TimescaleDB 2.32.2 and pgvector 0.8.7"]
                DATA[("Volume agriflow-pgdata: all tables and chunks")]
            end
        end
    end
    APP -->|"127.0.0.1:5433"| PG
    PGA -->|"127.0.0.1:5433"| PG
    PG --- TS --- DATA
    APP -->|"HTTPS"| ANT[("Anthropic API")]
    APP -->|"HTTPS"| VOY[("Voyage AI embeddings")]
```

The database runs in the Podman VM, and the Python code runs on the Mac and connects to `127.0.0.1:5433`. The data lives in a named volume, so it survives a container restart. Only the database runs the scheduled jobs.

### 17.9 Phase 10 status by component

| Component | Status | Where |
|---|---|---|
| Hypertables: soil moisture, soil temperature, weather, irrigation | Built | Migrations `3e8b1d6f0a24`, `c4a7e2f19b30`, `7d2a9e4c1b58` |
| Compression and retention on all four | Built | Same migrations |
| Daily aggregate `soil_moisture_daily`, refreshed hourly | Built, read by the service and the Readings screen (not yet by the agents) | Migration `5b9d0c2a7f41`, `agriflow.db.aggregates`, `GET /fields/{id}/soil-moisture/daily` |
| Simulated data, labelled `simulated` | Built | `forecasting/simulate.py`, `scripts/seed_readings.py` |
| CSV import with all-or-nothing validation | Built, not run on a real file | `imports/readings_csv.py`, `scripts/import_readings.py` |
| Live sensor feed | Planned | Needs sensors |
| Seasonal soil moisture forecast, 1 to 72 hours | Built | `forecasting/baseline.py` |
| Forecast uses rain or temperature as inputs | Planned | Not built |
| Assistant tools: soil moisture, temperature, weather, irrigation, forecast | Built | `agents/tools.py` |
| Read-only API routes for readings and the forecast scorecard | Built | `api/routes/readings.py` |
| Readings screen: soil moisture chart, forecast, scorecard, irrigation, rain | Built | `frontend/src/components/ReadingsScreen.tsx` |
| Code execution for statistics | Built, on by default | `AGRIFLOW_CODE_EXECUTION` |
| Pattern analysis across rain, temperature and moisture | Planned | Not built |
| Evaluation cases for readings and statistics | Built, 21 cases in baseline | `evals/cases.json` |
| Voyage AI payment method | Open | Owner decision |

---

## 18. SDK and build data flow

This section shows two flows. The first is how a request reaches Claude through the Anthropic SDK, and the only place that does so. The second is how the project is built, tested and run on a developer's machine.

### 18.1 Anthropic SDK: one client, one path

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart LR
    SCREEN["React screen<br/>frontend/src/components"]
    API["FastAPI route<br/>api/routes"]
    SVC["Service<br/>chat, agent, recommendation, documents"]
    CLIENT["claude/client.py<br/>the only app module that imports the SDK"]
    SDK["Anthropic SDK<br/>Anthropic() built once"]
    MOCK["claude/mock.py<br/>when AGRIFLOW_MOCK_CLAUDE is true"]
    API_CLOUD[("Anthropic API")]
    LOG["log_usage: tokens, cache use, cost"]
    ERR["Errors: 503 unavailable, 502 unusable reply"]

    SCREEN --> API --> SVC --> CLIENT
    CLIENT -->|"mock mode"| MOCK
    CLIENT -->|"live mode"| SDK --> API_CLOUD
    CLIENT --> LOG
    SDK -. "connection or status error" .-> ERR
    ERR -.-> SCREEN

    classDef claude fill:#ede7f6,stroke:#5e35b1,color:#000
    class CLIENT,SDK,API_CLOUD claude
```

| Step | Where | Rule |
|---|---|---|
| The SDK client is created once | `get_client()` in `claude/client.py` | No app code creates an Anthropic client; tests import only its error types |
| Model and limits come from config | `agriflow.config` | No model names or token limits in feature code |
| Every call logs its usage | `log_usage` | Tokens, cache reads and writes, and estimated cost |
| Mock mode replaces the SDK | `claude/mock.py` | Tests and offline work spend nothing |
| Failures become safe messages | `ModelUnavailableError`, `ModelReplyError` | The user never sees a stack trace or the key |

### 18.2 Build and run: from clone to running app

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart TB
    ENV[".env<br/>API keys, never committed"]
    VENV["python -m venv .venv<br/>pip install -e '.[dev]'"]
    DB[("PostgreSQL 18 with TimescaleDB and pgvector<br/>port 5433, container agriflow-db")]
    MIG["alembic upgrade head<br/>creates the tables"]
    SEED["seed_readings.py, load_fixtures.py<br/>optional sample data"]
    TEST["pytest: no credits, mock mode"]
    LINT["ruff check ."]
    API["uvicorn agriflow.api.main:app<br/>port 8000"]
    NPM["npm install and npm run build<br/>frontend/dist"]
    VITE["npm run dev<br/>port 5173, proxies API routes to 8000"]
    GATE["python -m evals --live --gate<br/>spends credits, before a merge"]

    ENV --> VENV
    VENV --> MIG
    DB --> MIG
    MIG --> SEED
    VENV --> TEST
    VENV --> LINT
    MIG --> API
    ENV --> API
    NPM --> VITE
    API --> VITE
    API --> GATE
```

| Command | What it proves | Costs credits |
|---|---|---|
| `pytest` | The code and the mock paths work | No |
| `ruff check .` | Style and common mistakes | No |
| `npm run build` | The React app compiles | No |
| `python -m evals --live --gate` | No passing case has regressed | Yes |

The database runs in Podman and is never part of the Git repository. The `.env` file holds the keys and is ignored by Git. Generated folders such as `.venv`, `frontend/node_modules`, `frontend/dist`, `batch_runs` and `evals/results` are not committed.


## 19. MCP server (Phase 11)

The MCP server lets a client such as Claude Desktop read the farm data. It is a second entry point beside the FastAPI routes, and it reuses the same services. It does not add rules of its own.

```mermaid
%%{init: {'theme': 'default', 'flowchart': {'useMaxWidth': false, 'htmlLabels': true}, 'sequence': {'useMaxWidth': false}, 'er': {'useMaxWidth': false}, 'themeVariables': {'fontSize': '16px'}}}%%
flowchart LR
    client([Claude Desktop or another MCP client]) -->|stdio, started by the client| server[MCP server<br/>mcp_server/server.py]
    server --> tools[Tool functions<br/>mcp_server/tools.py]
    tools --> services[Existing services<br/>field, crop, batch answer, readings]
    services --> repos[Repositories]
    repos --> db[(PostgreSQL)]
    tools --> openmeteo[Open-Meteo<br/>public REST API, no key]

    classDef built fill:#c8e6c9,stroke:#2e7d32,color:#000
    class server,tools built
```

| Tool | What it returns | Reads |
|---|---|---|
| `list_farms` | Every farm: id, name, region | farms |
| `list_fields(farm_id)` | The fields on one farm | fields |
| `get_field(field_id)` | One field, with its crops and their dates | fields, crops |
| `get_batch_answer(field_id)` | The newest saved batch answer, or null, with a `stale` flag | batch_answers, fields, crops |
| `soil_moisture_summary(field_id, days)` | Soil moisture over 1 to 30 days: latest reading, min, max, daily average | soil moisture readings, fields |
| `irrigation_summary(field_id, days)` | Watering events over 1 to 30 days, with the total water applied in mm | irrigation events, fields |
| `get_farm_weather(farm_id, days)` | Live weather for a farm, using the coordinates stored on it. Says so if the farm has none | farms. Calls Open-Meteo |
| `get_weather_forecast(latitude, longitude, days)` | Live weather now and a daily outlook for up to 7 days, from Open-Meteo | Nothing in the database. Calls Open-Meteo, a public REST API |

Besides tools, the server offers two other MCP features:

- **Resource** `agriflow://farms/summary`: a plain-text list of every farm and its fields, with areas and soil types. A client reads it directly, without calling a tool.
- **Prompt** `morning_review`: a ready-made instruction that asks the model to check every field's soil moisture and irrigation, and to report the weather for farms that have coordinates. The user picks it from the client's menu.

Every tool is read-only and marked `readOnlyHint`. None of them calls Claude, so a client can use them freely without spending credits.

The two weather tools are the exception to the database rule: they make an HTTP call to Open-Meteo, so they are marked `openWorldHint`. `get_weather_forecast` needs coordinates in the call. `get_farm_weather` uses the coordinates stored on the farm, which you add with `PUT /farms/{id}` (latitude and longitude, both optional). Farms without coordinates get a clear message instead of a forecast. Each call has a 10-second timeout, and a failure becomes one clear message for the client.

**How a question flows.** The sequence below shows one question from start to answer. The app discovers the tools, Claude chooses one, and you approve each call before it runs.

```mermaid
sequenceDiagram
    actor U as You
    participant A as Claude Desktop (MCP client)
    participant M as Claude model
    participant S as agriflow MCP server
    participant D as PostgreSQL
    A->>S: initialize (handshake)
    A->>S: tools/list (what can you do?)
    S-->>A: names, descriptions, input schemas
    U->>A: What farms do I have?
    A->>M: question and tool list
    M-->>A: request list_farms
    A->>U: Allow this call?
    U-->>A: Allow once
    A->>S: tools/call list_farms
    S->>D: read farms
    D-->>S: rows
    S-->>A: result
    A->>M: result
    M-->>A: answer
    A-->>U: answer
```

**What leaves your Mac.** The diagram shows where data goes. Tool results are sent to the Claude model in the cloud, so they are shared with Anthropic. The weather tool sends only the coordinates to Open-Meteo.

```mermaid
flowchart LR
    subgraph mac[Your Mac]
        app[Claude Desktop] -->|stdio, no network port| srv[agriflow MCP server]
        srv --> db[(PostgreSQL)]
    end
    app -->|question and tool results| cloud[Claude model in the cloud]
    srv -->|coordinates only| om[Open-Meteo]
```

**How it connects.** The client starts the server as a child process and talks to it over standard input and output. The server opens no network port. It runs under the same user and reads the same `.env` file as the API, from the project folder.

**Claude Desktop configuration.** Add this to the Claude Desktop configuration file, after replacing the two paths with the project's location on your Mac. The `cwd` is needed so the server finds `.env`.

```json
{
  "mcpServers": {
    "agriflow": {
      "command": "/path/to/agriflow-ai/.venv/bin/python",
      "args": ["-m", "agriflow.mcp_server"],
      "cwd": "/path/to/agriflow-ai"
    }
  }
}
```

**Privacy.** Whatever a tool returns is sent to the client, and for Claude Desktop that means it reaches Claude. The tools return farm and field names, areas, crops, saved recommendations, soil moisture and irrigation history for a field, and weather for the coordinates you give. The weather call sends only those coordinates to Open-Meteo. They never return the API key or the contents of `.env`. The server reads the database address from `.env`, as the API does. Tell the client only what you're happy to share.

**Checks.** `pytest` covers the tools, the readings and weather tools, the farm coordinates, the resource and the prompt (225 tests pass). Over stdio, the server lists eight tools, one resource and one prompt, and returns real data from the database, including simulated readings. The MCP Inspector connected, listed the tools, and ran the weather tool.
