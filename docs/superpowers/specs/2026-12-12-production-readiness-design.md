# Production-readiness design

## Intent

Turn the existing prompt/response cache prototype into a safe, testable local service without changing its FastAPI, Redis, OpenAI, Flask, or vanilla-JavaScript stack. The user delegated implementation choices and asked for tested changes, a co-authored commit, a push, and a genuine pull request.

## Goals

- Prevent cached responses from crossing model, token-limit, or temperature boundaries.
- Use exact request matching by default; make semantic matching explicit opt-in.
- Avoid blocking Redis `KEYS` calls and bound the in-memory fallback.
- Serve one real metrics dashboard with no simulated production data.
- Protect destructive endpoints with an admin key and delete only application-owned Redis keys.
- Align Docker ports, health checks, configuration, and documentation.
- Add repeatable tests for cache, API, and dashboard behavior.
- Keep secrets, logs, PID files, bytecode, and backup artifacts out of Git.

## Non-goals

- A distributed vector database or approximate-nearest-neighbor migration.
- Multi-tenant authentication, billing-grade pricing, or provider migrations.
- A new frontend framework or a feature-rich prompt composer.
- Guaranteeing GitHub achievements, which GitHub awards under its own rules.

## Approaches

1. **Chosen: focused hardening.** Keep the current services, introduce versioned request-scoped cache keys and indexed semantic candidates, serve the simple static dashboard, and add tests. This delivers a coherent improvement with a reviewable diff.
2. **Full rewrite.** Introduce async providers, vector search, a new frontend, and authentication throughout. Rejected as excessive and risky for this small prototype.
3. **Documentation-only changes.** Rejected because the cache correctness, inactive dashboard, and unsafe administration defects would remain.

## Design

### Cache

A cache entry is identified by SHA-256 over canonical JSON containing the prompt, model, `max_tokens`, and temperature. Exact lookup reads that entry directly without generating an embedding. Entries and Redis indexes use the `prompt-cache:` prefix and a versioned key scheme.

When `CACHE_SEMANTIC_ENABLED=true`, lookup embeds the prompt and compares only entries whose generation settings hash matches. Redis candidate IDs come from a settings-specific set rather than `KEYS embeddings:*`. Storage and clearing use pipelines and `SCAN`; unrelated Redis keys are never flushed. The process-memory fallback enforces a configurable oldest-entry eviction limit.

### API and dashboard

FastAPI endpoints remain synchronous so blocking provider, embedding, and Redis work runs in FastAPI's thread pool rather than the asynchronous event loop. `/cache/clear` requires `X-Admin-Key`; if `ADMIN_API_KEY` is unset, the endpoint is disabled. Provider details and internal exception strings are logged, not returned to clients. CORS defaults to local dashboard origins.

Flask serves `dashboard/static/index.html` and its existing JavaScript. The duplicate simulated dashboard is removed. Flask exposes `/api/health`, returns metrics from the same namespaced Redis keys, handles fetch failures visibly, and does not enable debug mode by default.

### Delivery

Initialize `main` with a clean baseline, implement on a feature branch, verify the complete suite, create a commit containing the configured user and Claude Code co-author trailers, then push and open one PR after GitHub authentication and repository visibility are confirmed.

## Constraints

- Python 3.11 in Docker; no new runtime framework.
- Exact matching is the default (`CACHE_SEMANTIC_ENABLED=false`).
- No real OpenAI calls or external Redis are needed by automated tests.
- No `.env` contents may be printed, committed, or sent to an external service.
- GitHub badges must result only from genuine collaboration and PR activity.

## Builder discretion

Small implementation details such as helper names, test fixture structure, and error-message wording may be chosen during native execution as long as the public behavior above remains unchanged.
