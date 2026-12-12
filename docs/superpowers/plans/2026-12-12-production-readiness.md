# Production Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing prompt/response cache correct by construction at its cache boundary, useful through a real dashboard, safer to operate, and verifiable with automated tests.

**Architecture:** Preserve FastAPI, Redis, OpenAI, Flask, and vanilla JavaScript. Add versioned request-scoped cache entries with exact lookup by default and settings-indexed semantic lookup by opt-in; replace the duplicate UI with the existing static metrics client and secure application-owned Redis operations.

**Tech Stack:** Python 3.11, FastAPI, Pydantic, Redis, OpenAI Python SDK, Flask, JavaScript, pytest, fakeredis, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-12-production-readiness-design.md`

## Global Constraints

- Exact matching defaults to on; semantic matching requires `CACHE_SEMANTIC_ENABLED=true`.
- Cache identity includes prompt, model, `max_tokens`, and temperature.
- No production Redis `KEYS` or `FLUSHDB` calls and no unbounded memory fallback.
- Tests never require paid provider calls or a running Redis service.
- Secrets and runtime artifacts are ignored and never inspected for delivery.
- Native execution is selected by the user's delegation of implementation choices.

## Review Focus

- Identical prompts with different generation settings must miss: `test_cache.py::test_generation_settings_isolate_entries`.
- Semantic lookalikes must not be returned under default configuration: `test_cache.py::test_semantic_matching_is_opt_in`.
- A full fallback must evict the oldest entry: `test_cache.py::test_fallback_evicts_oldest_entry`.
- Clearing a shared Redis database must preserve foreign keys: `test_cache.py::test_clear_preserves_unrelated_redis_keys`.
- Destructive HTTP requests without valid admin credentials must fail without clearing data: `test_api.py::test_clear_requires_admin_key`.

---

### Task 1: Cache correctness and bounded storage

**Files:**
- Modify: `app/cache.py`, `app/config.py`, `app/embeddings.py`
- Create: `tests/conftest.py`, `tests/test_cache.py`, `requirements-dev.txt`

**Interfaces:**
- `PromptCache.find_cached(prompt, model, max_tokens, temperature) -> Optional[Tuple[str, dict, float]]`
- `PromptCache.store_prompt(prompt, response, model, tokens_used, cost, embedding, max_tokens, temperature) -> str`
- `PromptCache.clear_all()` deletes only `prompt-cache:` keys.
- `PromptCache.get_metrics()` returns accurate application metrics including `cached_prompts` and `avg_similarity`.

- [ ] Write failing fakeredis tests for exact hits, generation-setting isolation, semantic opt-in, settings-restricted semantic candidates, fallback eviction, and preservation of unrelated keys.
- [ ] Run `python -m pytest tests/test_cache.py -v`; confirm failures are caused by missing or old behavior.
- [ ] Implement canonical request hashes, versioned namespaced Redis keys, settings indexes, direct exact lookup, optional semantic lookup, pipelined writes, SCAN-based deletion, and bounded oldest-first fallback eviction.
- [ ] Run the cache tests and full suite; confirm green.
- [ ] Commit the isolated cache change with the required co-author trailers.

### Task 2: Safe API behavior

**Files:**
- Modify: `app/app.py`, `app/models.py`, `app/config.py`, `requirements.txt`
- Create: `tests/test_api.py`

**Interfaces:**
- `POST /cache/clear` requires `X-Admin-Key`; unset server configuration returns 503 and an incorrect key returns 403.
- `GET /health` reports `cache` as `redis` or `memory` and uses `degraded` for fallback.
- `GET /metrics` includes `cached_prompts` and measured `avg_similarity`.
- Errors returned to clients contain stable public messages, not raw provider/internal exception text.

- [ ] Write failing endpoint tests using isolated fake cache/provider dependencies for admin authentication, safe errors, health status, and metrics fields.
- [ ] Run `python -m pytest tests/test_api.py -v`; confirm the expected failures.
- [ ] Make routes synchronous, remove the global `httpx` monkey patch, add a pinned compatible `httpx`, add admin-key comparison and restrictive CORS defaults, use the new cache interface, and redact client-facing errors.
- [ ] Run API tests and the full suite; confirm green.
- [ ] Commit the isolated API change with the required co-author trailers.

### Task 3: Working dashboard and consistent containers

**Files:**
- Modify: `dashboard/dashboard.py`, `dashboard/static/index.html`, `dashboard/static/script.js`, `dashboard/static/style.css`, `Dockerfile.api`, `Dockerfile.dashboard`, `docker-compose.yml`
- Delete: `dashboard/index.html`, `dashboard/script.js`, `dashboard/style.css`
- Create: `tests/test_dashboard.py`, `.env.example`, `.gitignore`, `.dockerignore`

**Interfaces:**
- Flask `/` returns the static metrics UI; `/api/health` returns JSON; `/api/metrics` reads namespaced metrics.
- Compose exposes FastAPI on host port 5000 and Flask on 8000; Redis remains internal.
- Browser polling handles HTTP failures and preserves consistent chart units.

- [ ] Write failing Flask tests for served assets, health, metrics, and Redis failure responses; add a static check that the served page loads the real script.
- [ ] Run `python -m pytest tests/test_dashboard.py -v`; confirm expected failures.
- [ ] Serve the simple static UI, remove simulated duplicate assets, add health/status handling, fix chart updates, disable debug by default, and align Compose and ignore files.
- [ ] Run dashboard tests, JavaScript syntax checks, Python parsing, and the full suite; confirm green.
- [ ] Commit the isolated dashboard/container change with the required co-author trailers.

### Task 4: Documentation, review, and delivery

**Files:**
- Modify: `README.md`, configuration examples as needed
- Create: `.github/workflows/tests.yml`

**Interfaces:**
- README startup commands use host API port 5000 and document exact/semantic modes and admin-key behavior.
- CI runs the same no-provider test suite on Python 3.11.

- [ ] Add CI and rewrite inaccurate setup, architecture, endpoint, security, and testing documentation.
- [ ] Run all tests, AST parsing, JavaScript checks, `git diff --check`, and a secret-safe staged-file review.
- [ ] Obtain an independent code review and address confirmed findings through failing tests where behavior changes.
- [ ] Commit documentation/CI, push the clean baseline and feature branch after authentication, open one PR, and report the URL plus any remaining GitHub achievement limitations.
