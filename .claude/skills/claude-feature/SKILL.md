---
name: claude-feature
description: Use when adding or changing any Claude/Anthropic API feature in AGRIFLOW-AI (messages, streaming, tools, structured output, caching, batches, vision, MCP). Enforces the SDK, model, cost-logging and testing rules.
---

# Adding a Claude feature to AGRIFLOW-AI

1. Read `CLAUDE.md` (Claude usage rules) first.
2. Use the official `anthropic` SDK. Get the client from `agriflow.claude.client.get_client()`.
3. Take the model from `agriflow.config.settings` (`model` or `orchestrator_model`). Never hardcode.
4. Set `max_tokens` from `settings.max_output_tokens`.
5. Log usage with `log_usage(response)`. It prints input/output tokens and the estimated cost.
6. Add a unit test that runs in mock mode (no network). Run `pytest` before finishing.
7. Note the CCA exam topic the feature practises in the module docstring.

Current model IDs: Haiku 5.5 `claude-haiku-5-5` (default), Sonnet 5.5 `claude-sonnet-5-5` (orchestrator, complex reasoning). Do not use Opus at runtime.
