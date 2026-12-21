# Claude concepts: learning track

This guide runs alongside the build. For each concept, read the explanation, find the code named, try the exercise, then check the test questions at the end.

Part A covers what we've already built (Phases 1 to 7). Part B covers what's planned. Part C has test questions with answers.

---

## Part A: Concepts from the built phases

### 1. The Messages request and reply (Phase 1)

**What it is:** a request holds the model, a `max_tokens` limit, an optional `system` prompt, and `messages`. Each message has a role (`user` or `assistant`) and content, which is either a string or a list of blocks. The reply holds a list of content blocks, a `stop_reason` and `usage`.

**Where in the code:** `scripts/hello_claude.py`, `src/agriflow/claude/client.py`.

**Exercise:** set `max_tokens` to 20 in `hello_claude.py` and run it. Note the `stop_reason`, then restore 512.

**Common mistake:** treating `response.content` as one string. Join only the blocks whose type is `text`, as `text_of` does.

### 2. Stop reasons (Phases 1, 6, 7)

**What it is:** `stop_reason` says why Claude stopped.
- `end_turn`: the answer is complete.
- `max_tokens`: the reply hit the limit and was cut off.
- `tool_use`: Claude is asking for a tool to run.
- `refusal`: Claude declined the request.

**Where in the code:** the branches in `agents/farm_agent.py`, and the checks in `parse_structured` and `ask_with_document`.

**Exercise:** ask the soil report a long question with `AGRIFLOW_MAX_DOCUMENT_TOKENS=100`. Confirm you get the "too long for one reply" message.

**Common mistake:** reading the text without checking `stop_reason`. A cut-off reply looks like a normal answer. This is exactly what caused the blank soil report answers.

### 3. Output budget, hidden thinking and effort (Phases 5 to 7)

**What it is:** `max_tokens` is a hard cap on everything Claude generates. On Haiku 5.5, thinking is on by default, and the thinking uses that same budget even though it isn't shown. Thinking can be turned off with `thinking={"type": "disabled"}`, and `output_config={"effort": "low"}` makes the model work less hard.

**Where in the code:** `ask_with_document` in `claude/client.py`, and the limits in `config.py`.

**Exercise:** call the soil report with thinking on and then off, and compare the `output_tokens` in the usage log.

**Common mistake:** assuming hidden tokens are free. You pay for them, and they can leave no visible answer.

### 4. Context and conversation history (Phase 5)

**What it is:** the API keeps no memory between requests. Each request must include the history you want Claude to see, so you pay for it again every turn. Trimming keeps the last N turns, and the conversation must still open with a user message.

**Where in the code:** `ChatService.prepare` in `services/chat_service.py` (the limit is `MAX_HISTORY_TURNS`).

**Exercise:** send 12 turns in a test and print how many messages reach Claude. Confirm the first one is a user message.

**Common mistake:** trimming without thinking about what's lost. A fact the user gave in turn 1 disappears after trimming. Prompt caching (Part B) reduces the cost of repeating history.

### 5. System prompts and grounding (Phases 5, 6, 7)

**What it is:** the system prompt sets the role and the rules. Grounding means the answer uses only the data supplied, and says so when that data is missing rather than guessing.

**Where in the code:** `AGRONOMIST_RULES`, `RECOMMENDATION_TASK`, `DIAGNOSIS_TASK` and `REPORT_TASK`.

**Exercise:** ask the soil report "What is the rainfall forecast?" The answer should say the report doesn't cover it.

**Common mistake:** believing instructions enforce behaviour. They guide it. Hard rules, such as the 1000-character limit or the required fields, must also be checked in code.

### 6. Structured outputs (Phases 6, 7)

**What it is:** you give the SDK a Pydantic model, and it asks Claude to reply in that shape. `messages.parse` validates the reply and returns `parsed_output`, or `None` if the reply doesn't fit.

**Where in the code:** `parse_structured` in `claude/client.py`, with `FieldRecommendation` and `DiagnosisAssessment`.

**Exercise:** in a test, change a `Literal` value in the mock response to something not in the list, and see that validation fails.

**Common mistake:** relying only on constraints such as `min_length` in the schema. Check the important ones in code as well.

### 7. Tool use and the agentic loop (Phase 6)

**What it is:** each tool has a name, a description and an input schema. When Claude wants a tool, the reply contains `tool_use` blocks with an id, a name and input. You send back `tool_result` blocks, each with the matching id, the content, and `is_error` if the call failed. You repeat until `stop_reason` is `end_turn`.

**Where in the code:** `agents/tools.py` (definitions and the executor) and `agents/farm_agent.py` (the loop).

**Exercise:** ask the assistant "How many farms do I have?" and read `tools_used`. Then ask about a farm id that doesn't exist and read the error the tool returns.

**Common mistakes:**
- Sending each tool result in a separate message. Send all results for one turn together.
- Writing vague tool descriptions. Claude chooses tools from their descriptions, so they matter more than the names.
- Not limiting the number of rounds. Our limit is `AGRIFLOW_MAX_TOOL_ROUNDS`.

### 8. Images and PDFs with citations (Phase 7)

**What it is:** an image is sent as a block with its media type, which we detect from the file's first bytes. A PDF is sent as a document block. With citations enabled, the text blocks in the reply carry `citations`, and each page citation includes the quoted text and page number.

**Where in the code:** `services/diagnosis_service.py` (images) and `ask_with_document` in `claude/client.py` (PDFs).

**Exercise:** compare a typed PDF with a scanned one. The typed report should return citations, and the scanned one should not.

**Common mistake:** assuming every PDF can be cited. Citations depend on the text layer in the file. Large photos also cost more input tokens, which is why resizing is planned for Phase 9.

---

### 9. Embeddings and vector search (Phase 8)

**What it is:** an embedding model turns text into a list of numbers (here 1,024 of them) so that passages with similar meaning get similar numbers. A question is embedded the same way, and the closest passages are found by comparing numbers (cosine distance). Documents and questions must use the same model, and they use different input types (`document` and `query`), as the model expects.

**Where in the code:** `embeddings/voyage.py` (the only place Voyage is called), `repositories/knowledge_repository.py` (the search), `db/models.py` (the vector column and index).

**Exercise:** raise `AGRIFLOW_MIN_SIMILARITY` to 0.9 and ask a question the document covers. The answer should be refused, which shows how strict the threshold is.

**Common mistake:** mixing embedding models. Vectors from different models can't be compared, so every document must be embedded with the same model as the questions.

### 10. Retrieval-augmented generation (Phase 8)

**What it is:** before Claude answers, the app searches your documents for the passages most relevant to the question, and Claude answers from those passages only. Retrieval means Claude doesn't need every document in each request, and the answer can cite where each fact came from. If no passage is close enough, the app refuses without calling Claude.

**Where in the code:** `knowledge/chunking.py` (splitting), `services/knowledge_service.py` (search, threshold, answer), `ask_with_passages` in `claude/client.py` (the answer).

**Exercise:** upload the Kentucky wheat guide and ask "What stand density is adequate?" Check that the cited page matches the passage text.

**Common mistake:** trusting an answer without checking the sources. Retrieval can pick a passage that is related but not the one the answer needs, so compare the cited passage with the answer.

### 11. Prompt caching (Phase 9)

**What it is:** if the start of a request is identical to an earlier one, Claude can reuse the stored processing for that start, instead of reading it again. You mark the end of the repeated part with `cache_control`. Reading from the cache costs about a tenth of the normal input price, and writing to it costs more than normal, once. The cache lasts about five minutes. Caching works on the whole prefix, in this order: tools, then system instructions, then messages. Any change earlier in the prefix stops later parts from being cached.

**Where in the code:** `cached_text` and the tool loop in `create_message`, and the document block in `ask_with_document`, both in `claude/client.py`.

**Exercise:** run the soil report cases together, and compare `cache_write_tokens` on the first case with `cache_read_tokens` on the next four in `evals/results/`.

**Common mistake:** putting something that changes, such as a timestamp or the question, before the part you want cached. That breaks the match, and the cache is never used.

### 12. Measuring tokens and cost (Phase 9)

**What it is:** each response reports how many input, output and cached tokens were used. The app records those per call, works out the cost from the price per million tokens, and adds the numbers up per evaluation case. Cached reads and writes are counted separately, because they are priced differently.

**Where in the code:** `log_usage` and `capture_usage` in `claude/client.py`, and `summarise_usage` in `evals/runner.py`.

**Exercise:** run one evaluation case and open its entry in the results file. Find the number of calls, and check that the cost matches the token counts and the prices.

**Common mistake:** comparing one run's cost with another's without checking answer length. Output length varies between runs, so use the total over the whole set.

### 13. Evaluation with fixed facts (Phase 9)

**What it is:** a set of fixed questions, each with facts that must or must not appear in the answer, a page that should be cited, or a refusal that is expected. Facts are checked by rules, so the result is the same each time. A fixture (a file with known contents) makes expected answers certain. The first full run is the baseline, and later changes must keep the baseline passing.

**Where in the code:** `evals/cases.json` (the questions), `evals/scoring.py` (the rules), `evals/fixtures/` (the known documents), `evals/runner.py` (runs the cases against the real services).

**Exercise:** change one expected fact in `cases.json`, such as the pH value, and run that case. It should fail, and the reason should be printed.

**Common mistake:** writing expected facts that are too loose, such as a single common word, which passes whatever the answer says.

---

### 14. MCP: tools, resources and prompts (Phase 11)

**What it is:** the Model Context Protocol is a standard way for an app to ask a server what it offers, then call it. A server offers three kinds of things: **tools** (actions with inputs, which Claude chooses to call), **resources** (documents the app reads as context), and **prompts** (templates the user picks). The app does the discovering and the calling. Claude chooses a tool from the descriptions the server gives.

```mermaid
sequenceDiagram
    participant A as App (MCP client)
    participant S as Server
    participant M as Claude
    A->>S: tools/list
    S-->>A: names, descriptions, input schemas
    A->>M: question and tool list
    M-->>A: use list_farms
    A->>S: tools/call list_farms
    S-->>A: result
    A->>M: result
    M-->>A: answer
```

**Where in the code:** `src/agriflow/mcp_server/`. `tools.py` holds the functions. `server.py` registers them and the descriptions the client sees. The tests are `tests/test_mcp_*.py`.

**Exercise:** run `python -m agriflow.mcp_server` through the MCP Inspector and open the Tools tab. Change one tool's docstring, reload, and check that the description in the Inspector changed.

**Common mistakes:**
- Vague docstrings. The docstring becomes the description Claude reads when it chooses a tool.
- Marking a tool read-only when it writes. The `readOnlyHint` is a promise to the client. The code must enforce it.
- Relying on the approval prompt for safety. It helps the person decide, but the server must still validate every argument.
- Exposing a server on the internet without authentication.

---

## Part B: Planned concepts

| Phase | Concept | What to learn | Exercise |
|---|---|---|---|
| 8 | RAG and citations | Chunking, embeddings, retrieval, answering only from retrieved passages | Change the chunk size, and measure how often the right passage is found |
| 9 | Prompt caching | `cache_control`, cache reads and writes in `usage`, when caching pays off | Send the same long prompt twice and compare the cached-token counts |
| 9 | Message Batches | Asynchronous jobs at a lower price, results keyed by `custom_id` | Batch 20 field recommendations and check the results come back in any order |
| 9 | Token counting | Counting tokens before sending, to set budgets | Count tokens for one photo at two sizes |
| 9 | Evaluations | Labelled questions, pass criteria, regression checks | Write 20 questions with known answers and score a prompt change |
| 10 | Forecasting and explanation | Separating a numeric forecast from Claude's explanation of it | Compare a simple forecast against Claude's own estimate |
| 12 | Multi-agent design | Coordinator and specialists, failure isolation, hand-off limits | Switch one specialist off and check the answer still helps |
| 13 | Memory and feedback | The memory tool, and ranking from accept and reject decisions | Record ten decisions and see whether the ranking changes |
| 14 | Guardrails | Prompt injection, human approval for changes, refusal handling | Put an instruction inside a PDF and check the assistant ignores it |
| 15 | Observability | Tracing each model and tool call, cost per feature | Find the most expensive feature in one day's usage |
| 16 | Model choice | Routing between models, comparing quality and cost | Run the same task on two models and compare |

---

## Part C: Test questions

1. Which field tells you a reply was cut off by your token limit?
2. Why must all tool results for one turn go in a single user message?
3. Why isn't a prompt enough to guarantee a rule, such as "never output a phone number"?
4. Why do we send the chat history again with every request?
5. What does `is_error: true` do in a tool result?
6. Why might a scanned PDF return no citations?

**Answers**

1. `stop_reason` equals `max_tokens`.
2. Claude expects the results together. Splitting them trains it to stop calling tools in parallel.
3. A prompt guides the model but doesn't enforce anything. A rule that must hold needs a check in code.
4. The API is stateless. It remembers nothing between requests, so each request has to include the history.
5. It tells Claude the tool call failed, so it can recover, for example by asking the user for a different id.
6. Citations are found in the text layer of the PDF. A scanned file is only an image of pages, so there is no text to cite.
