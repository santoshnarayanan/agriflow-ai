# AGRIFLOW-AI — Architecture Concerns and Technical Quality Register

**Purpose:** Track engineering depth, architectural quality, reliability and evidence across the 22-phase roadmap.

**Baseline:** Phases 1–10 reported complete by the project owner; phases 11–22 planned or in progress. Repository contents have not been independently inspected. All concerns below are potential risks, not confirmed defects. Phase mappings are indicative and should be reconciled with the actual roadmap. Sensor readings have been described as simulated; do not imply field validation without evidence.

## Instructions for Claude Code

> Read this register and the existing roadmap, architecture documentation, source code and tests. First perform a read-only gap assessment. For each concern, identify existing implementation evidence (file paths, symbols, tests and actual test results), missing evidence, severity and the smallest useful corrective action. Do not introduce frameworks or rewrite working components merely to satisfy this register. Propose changes before broad refactoring, preserve existing interfaces, and prioritize critical correctness and security issues. Never mark a concern verified without evidence. Distinguish tests actually executed from tests merely proposed. Do not expose secrets or proprietary client material. Update this register after each phase or PR. Explain the underlying engineering principles and trade-offs to the project owner, not just the code changes.

## Tracking conventions

Statuses: `Not assessed`, `Investigating`, `Planned`, `In progress`, `Verified`, `Deferred`, `Not applicable`. A deferred item needs a rationale and revisit trigger. Critical means prioritize before claiming the affected capability is ready; High means address or explicitly defer. Verification requires reproducible evidence, not merely an installed dependency or a passing demo.

| ID | Concern | Priority | Status |
|---|---|---|---|
| AC-01 | Overengineering and architectural complexity | High | Not assessed |
| AC-02 | Framework integration without understanding internals | High | Not assessed |
| AC-03 | Deterministic versus probabilistic execution | Critical | Not assessed |
| AC-04 | Multi-agent orchestration and dependencies | Critical | Not assessed |
| AC-05 | Claude API protocol and agentic loop | Critical | Not assessed |
| AC-06 | MCP tool design and security | Critical | In progress |
| AC-07 | Context management and agent isolation | High | Not assessed |
| AC-08 | RAG accuracy and evidence | High | Not assessed |
| AC-09 | Time-series forecasting reliability | High | Not assessed |
| AC-10 | Simulated versus real agricultural validation | High | Not assessed |
| AC-11 | Feedback loops and adaptive ranking | High | Not assessed |
| AC-12 | AI evaluation and regression testing | Critical | Not assessed |
| AC-13 | Guardrails and human approvals | Critical | Not assessed |
| AC-14 | Temporal durable execution and idempotency | Critical | Not assessed |
| AC-15 | Redpanda event delivery and consistency | High | Not assessed |
| AC-16 | Open-weight model selection and benchmarking | High | Not assessed |
| AC-17 | Computer vision accuracy and generalization | High | Not assessed |
| AC-18 | Observability, latency and cost | High | Not assessed |
| AC-19 | Authentication, authorization and tenant isolation | Critical | Not assessed |
| AC-20 | Kubernetes and deployment reliability | High | Not assessed |
| AC-21 | Model gateway and vendor independence | High | Not assessed |
| AC-22 | AI-generated code quality and technical ownership | Critical | Not assessed |
| AC-23 | Architecture decisions and reproducibility | High | Not assessed |
| AC-24 | Production readiness and portfolio claims | High | Not assessed |
| AC-25 | Two-week deadline and technical debt | High | Not assessed |

## Detailed review and acceptance criteria

### AC-01 — Overengineering and architectural complexity

- **Priority / phase:** High / All phases
- **Risk:** Adding infrastructure without a demonstrated requirement increases operational burden.
- **Review and mitigation:** Compare the simplest viable design with the proposed component; document workload, failure modes, ownership and measurable benefit.
- **Acceptance evidence:** ADR with alternatives and a working baseline; defer components without justified value.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-02 — Framework integration without understanding internals

- **Priority / phase:** High / All phases
- **Risk:** Framework abstractions can hide execution, state, retries and costs.
- **Review and mitigation:** Trace one request end to end; explain native API contracts, state transitions and framework responsibilities.
- **Acceptance evidence:** Sequence diagram and a minimal native API example; demonstrate debugging a failure without relying on framework magic.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-03 — Deterministic versus probabilistic execution

- **Priority / phase:** Critical / 10–14, 21–22
- **Risk:** LLM decisions cannot guarantee numerical correctness, permissions or mandatory business rules.
- **Review and mitigation:** Keep calculations, validation, authorization and mandatory workflow gates in code; use Claude for interpretation and bounded reasoning.
- **Acceptance evidence:** Tests with malformed model output and attempts to bypass rules; verify no invalid recommendation or unauthorized action.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-04 — Multi-agent orchestration and dependencies

- **Priority / phase:** Critical / 12
- **Risk:** Premature delegation, missing prerequisites and unbounded loops can produce invalid results.
- **Review and mitigation:** Use explicit dependency gates, typed outputs, parallel independent work, bounded retries and failure propagation.
- **Acceptance evidence:** Inject failed, delayed and missing specialist results; verify dependent tasks do not execute prematurely.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-05 — Claude API protocol and agentic loop

- **Priority / phase:** Critical / 10–12, 22
- **Risk:** Incorrect message roles, tool IDs or stop handling can break native tool execution.
- **Review and mitigation:** Preserve assistant content; return client tool results in user-role tool_result blocks with matching IDs; handle stop reasons, limits and errors.
- **Acceptance evidence:** Mock multiple tool calls, errors, truncation and iteration limits; verify valid message history and termination.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-06 — MCP tool design and security

- **Priority / phase:** Critical / 11
- **Risk:** Broad permissions, ambiguous schemas and untrusted tool output can cause unsafe actions.
- **Review and mitigation:** Define narrow typed tools, authorization at execution, validation, timeouts and structured errors; separate read and write capabilities.
- **Acceptance evidence:** Contract tests, unauthorized calls, malformed arguments and prompt-injection payloads; verify no privilege escalation.
- **Status:** In progress
- **Evidence (executed on branch `feature/phase-11-weather-tool`, 22 December 2026):**
  - `pytest`: 225 passed, including `tests/test_mcp_server.py`, `tests/test_mcp_readings.py`, `tests/test_mcp_farm_features.py` and `tests/test_weather.py`. Malformed inputs (out-of-range coordinates, days outside 1 to 30, unknown ids) are refused with clear messages, and the weather tests use a mock HTTP transport.
  - Read-only scope: all tools are marked `readOnlyHint`. No write tool exists, so privilege escalation through MCP is not possible today.
  - Live check: the server answered over stdio, and Claude Desktop called its tools after the person approved each call.
- **Not yet evidenced:** a test with a prompt-injection payload in farm data (for example a farm name that contains instructions), and a test that an unauthenticated remote caller is refused. Remote transport is not built.
- **Owner / next action:** next, add the prompt-injection contract test and a test that fails if any tool is added without a read-only annotation.

**Trust boundaries.** The diagram shows where the client, the server and external services meet. The approval step sits at the client. Tool results are data, and they can carry instructions from farm names or notes.

```mermaid
flowchart LR
    user([You]) -->|approve each call| app[Claude Desktop]
    app -->|stdio| srv[agriflow MCP server]
    srv --> db[(PostgreSQL)]
    srv -->|coordinates only| om[Open-Meteo]
    app -->|results as data| model[Claude model]
```

### AC-07 — Context management and agent isolation

- **Priority / phase:** High / 11–12, 15
- **Risk:** Shared transcripts inflate tokens and may leak irrelevant or sensitive data.
- **Review and mitigation:** Pass task-specific facts and constraints; return structured findings and evidence references; retain detailed traces separately.
- **Acceptance evidence:** Compare token use and answer quality against shared-context baseline; test cross-tenant isolation and evidence retrieval.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-08 — RAG accuracy and evidence

- **Priority / phase:** High / Existing RAG, 13–15
- **Risk:** Retrieved text can be irrelevant, stale or incorrectly cited.
- **Review and mitigation:** Build a labeled evaluation set; measure retrieval recall@k and grounded answer quality; track document provenance and freshness.
- **Acceptance evidence:** Include unanswerable and conflicting-source cases; verify citations actually support claims and abstention works.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-09 — Time-series forecasting reliability

- **Priority / phase:** High / 10
- **Risk:** Leakage, missing data and seasonal drift can make forecasts misleading.
- **Review and mitigation:** Use chronological backtesting, naive/seasonal baselines, appropriate error metrics and uncertainty estimates; distinguish forecasts from observations.
- **Acceptance evidence:** Report MAE/RMSE or suitable metrics by horizon and season; test missing readings, outliers, time zones and unit conversions.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-10 — Simulated versus real agricultural validation

- **Priority / phase:** High / 10, 17
- **Risk:** Synthetic readings and demo images cannot establish field performance.
- **Review and mitigation:** Label synthetic datasets and assumptions; separate simulation results from real-world evaluation; plan independent field validation.
- **Acceptance evidence:** Dataset provenance and reproducible simulation seeds; UI and README clearly state validation limitations.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-11 — Feedback loops and adaptive ranking

- **Priority / phase:** High / 13
- **Risk:** Noisy feedback and self-reinforcing ranking can degrade quality.
- **Review and mitigation:** Version ranking policies, separate feedback from ground truth, use offline evaluation and controlled rollout with rollback.
- **Acceptance evidence:** Compare baseline and candidate ranking on held-out examples; test biased or malicious feedback and rollback.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-12 — AI evaluation and regression testing

- **Priority / phase:** Critical / 13–15, all AI phases
- **Risk:** A successful demo does not establish reliability across inputs or model changes.
- **Review and mitigation:** Maintain versioned golden cases, adversarial cases and deterministic assertions; use human or calibrated model judgments for subjective quality.
- **Acceptance evidence:** Run regression suite in CI where feasible; report sample size, model version, thresholds and actual results.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-13 — Guardrails and human approvals

- **Priority / phase:** Critical / 14
- **Risk:** Prompt-only guardrails cannot enforce consequential action constraints.
- **Review and mitigation:** Use policy checks outside the model; separate recommendation from execution; bind approval to exact action, parameters and expiry.
- **Acceptance evidence:** Test denied, expired, modified and replayed approvals; verify no physical actuation or write occurs without authorization.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-14 — Temporal durable execution and idempotency

- **Priority / phase:** Critical / 21
- **Risk:** Retries can duplicate external side effects; nondeterministic workflow code can break replay.
- **Review and mitigation:** Keep workflow logic replay-safe; perform external calls in activities; define retry policies, timeouts, idempotency keys and compensation.
- **Acceptance evidence:** Kill workers mid-workflow, replay history and retry activities; verify recovery and no duplicate side effects.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-15 — Redpanda event delivery and consistency

- **Priority / phase:** High / 20
- **Risk:** Duplicates, ordering assumptions and schema changes can corrupt state.
- **Review and mitigation:** Define event keys, schemas, delivery semantics, consumer idempotency, offset handling and dead-letter/recovery policy. Consider transactional outbox when needed.
- **Acceptance evidence:** Test duplicate and out-of-order events, consumer restart, schema evolution and broker interruption.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-16 — Open-weight model selection and benchmarking

- **Priority / phase:** High / 16
- **Risk:** Model selection based on popularity may ignore quality, hardware, licensing and latency.
- **Review and mitigation:** Compare candidate models on the same task set, hardware and configuration; record licenses, quantization and resource requirements.
- **Acceptance evidence:** Report quality, latency, throughput, memory and cost with reproducible settings; compare against current Claude baseline.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-17 — Computer vision accuracy and generalization

- **Priority / phase:** High / 17
- **Risk:** Data leakage and domain shift can inflate crop-disease classification scores.
- **Review and mitigation:** Split by farm/plant/session where applicable; track class imbalance, per-class precision/recall, confidence and unknown inputs.
- **Acceptance evidence:** Held-out evaluation, confusion matrix, low-quality image tests and explicit limits on diagnostic claims.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-18 — Observability, latency and cost

- **Priority / phase:** High / 15, 19–22
- **Risk:** Without traces and budgets, failures and runaway agent calls are difficult to diagnose.
- **Review and mitigation:** Correlate request, agent, tool and workflow IDs; record latency, token usage, errors and estimated costs without logging secrets.
- **Acceptance evidence:** Trace a complete request; simulate tool failure and budget exhaustion; report p50/p95 latency with sample size.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-19 — Authentication, authorization and tenant isolation

- **Priority / phase:** Critical / 18–19, 22
- **Risk:** UI-only access checks or shared retrieval namespaces can expose data.
- **Review and mitigation:** Enforce identity and resource-level permissions server-side, including tools, caches, vector stores and events; protect secrets.
- **Acceptance evidence:** Cross-tenant access tests, expired/invalid token tests and privilege escalation tests; verify audit records.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-20 — Kubernetes and deployment reliability

- **Priority / phase:** High / 19
- **Risk:** A complex deployment can obscure basic reliability and increase maintenance.
- **Review and mitigation:** Establish reproducible local baseline; use readiness/liveness probes, resource limits, external secrets, migrations and rollback procedures.
- **Acceptance evidence:** Deploy from clean environment, restart pods, test readiness and rollback; document resource needs and backup/restore scope.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-21 — Model gateway and vendor independence

- **Priority / phase:** High / 22
- **Risk:** A lowest-common-denominator abstraction can hide provider-specific behavior.
- **Review and mitigation:** Define a capability-aware interface for tool use, structured output, streaming and errors; explicitly handle unsupported capabilities and fallback policies.
- **Acceptance evidence:** Provider contract tests, timeout and rate-limit tests; verify fallback does not silently weaken security or quality.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-22 — AI-generated code quality and technical ownership

- **Priority / phase:** Critical / All phases
- **Risk:** Generated code may contain insecure defaults, dead code or misunderstood abstractions.
- **Review and mitigation:** Review diffs, dependencies, licenses and error paths; run lint, type checks, tests and secret scanning; explain critical paths yourself.
- **Acceptance evidence:** Reproduce a bug, explain root cause, implement or review a fix and demonstrate passing regression tests.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-23 — Architecture decisions and reproducibility

- **Priority / phase:** High / All phases
- **Risk:** Undocumented choices make the system difficult to reproduce or defend in interviews.
- **Review and mitigation:** Maintain concise ADRs with alternatives, trade-offs and revisit triggers; pin dependencies and document configuration and data setup.
- **Acceptance evidence:** A clean checkout can run the documented core demo; ADRs link to implementation and evidence.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-24 — Production readiness and portfolio claims

- **Priority / phase:** High / All phases
- **Risk:** A local demo or simulated workload may be mistaken for production validation.
- **Review and mitigation:** Separate implemented, tested, benchmarked and deployed capabilities; document threat model, operational limitations and known gaps.
- **Acceptance evidence:** README claims match reproducible evidence; no unsupported accuracy, scale, availability or real-world deployment claims.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

### AC-25 — Two-week deadline and technical debt

- **Priority / phase:** High / 11–22
- **Risk:** Completing every integration can crowd out verification and deep learning.
- **Review and mitigation:** Prioritize a coherent end-to-end vertical slice; timebox experiments; defer optional infrastructure with explicit rationale.
- **Acceptance evidence:** Release checklist, passing core tests, documented deferred work and a repeatable demonstration.
- **Status:** Not assessed
- **Evidence / owner / next action:** TBD

## Suggested two-week triage (adjust after repository assessment)

| Days | Focus | Exit evidence |
|---|---|---|
| 1–2 | Read-only audit, roadmap reconciliation, core API and forecast baseline | Gap report, reproducible baseline, prioritized issues |
| 3–5 | MCP, agentic loop, dependency gates, context isolation | End-to-end tool and orchestration tests |
| 6–8 | Evaluation, guardrails, feedback and security | Regression suite, approval and access-control tests |
| 9–11 | Observability and justified infrastructure integrations | Traces, failure recovery tests, measured resource use |
| 12–14 | Release hardening, documentation and demo | Clean setup, verified claims, known limitations and backlog |

This is a triage plan, not a commitment to finish all twelve remaining phases. Defer optional integrations if core correctness is not established. Do not claim production readiness solely because all phases are marked complete.

## Per-PR tracking template

```markdown
### AC-XX — Concern name
- Status:
- Phase / PR / commit:
- Existing implementation (path and symbol):
- Gap and severity:
- Decision and alternatives:
- Change made:
- Test command actually executed:
- Actual result and evidence location:
- Remaining limitations:
- Owner / next action / revisit date:
```

## Technical mastery checkpoint

For each major component, the project owner should be able to explain: why it exists, how it works internally, what happens when it fails, how correctness is measured, what simpler alternative was considered, and how to reproduce the evidence. Framework integration is not a substitute for understanding model behavior, distributed systems or ML evaluation. For deep learning specifically, separately study mathematical foundations, backpropagation, PyTorch training, transformer internals, fine-tuning and inference; use the forecasting and vision components as practical laboratories where appropriate.

## First task to give Claude Code

Read this file and the actual project roadmap. Produce a read-only assessment table for all 25 concerns with status, code evidence, missing evidence, proposed minimal change and priority. Do not modify implementation yet. Identify the five highest-impact issues and explain why they matter. Ask for approval before undertaking broad changes. After approval, implement incrementally and update this register with actual verification results.
