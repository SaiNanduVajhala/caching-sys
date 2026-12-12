# Smart Prompt Caching System

A production-ready system to cache LLM prompts and responses using Redis, detect similar prompts via embeddings, and track cost savings in real-time.

## Architecture Overview

```
┌─────────────────┐    ┌──────────────────┐    ┌────────────────────┐    ┌─────────────────────┐
│   Client UI     │    │   FastAPI API    │    │    Redis Cache     │    │  Metrics Dashboard  │
│ (Gemini, etc.)  │───▶│ (Prompt Processing│◀───▶│ (Embeddings,       │◀───│   (Flask + Chart.js)│
│                 │    │  & Caching Logic)│    │  Responses, Metrics)│    │                     │
└─────────────────┘    └──────────────────┘    └────────────────────┘    └─────────────────────┘
                              │
                              ▼
                      ┌─────────────────┐
                      │  LLM Provider   │
                      │ (OpenAI/Gemini) │
                      └─────────────────┘
```

## System Components

This implementation consists of four main services:

1. **API Server (FastAPI)** - Handles prompt submission, caching logic, and LLM integration
2. **Embedding Service** - Uses sentence-transformers/all-MiniLM-L6-v2 to convert prompts to vector embeddings for similarity detection
3. **Redis Cache** - Stores prompt embeddings, LLM responses, and real-time metrics with automatic expiration
4. **Metrics Dashboard** - Flask-based UI with Chart.js for real-time monitoring of cache performance

## Key Features

- **Exact Matching by Default**: Cache identity includes prompt, model, `max_tokens`, and temperature. Identical prompts with different generation settings are isolated.
- **Semantic Matching Opt-In**: Set `CACHE_SEMANTIC_ENABLED=true` to enable cosine similarity lookups (threshold 0.85) within the same generation settings.
- **Real-time Metrics Tracking**: Monitors cache hits/misses, token savings, cost savings, and average similarity in real-time.
- **LLM Provider Agnostic**: Designed for OpenAI but adaptable to other LLMs.
- **Dockerized Deployment**: Fully containerized with docker-compose for consistent deployment.
- **Safe Administration**: Destructive endpoints protected by `X-Admin-Key` header; `FLUSHDB`/`KEYS` never used.
- **Bounded Fallback**: In-memory fallback cache evicts oldest entries when full (default 1000 entries).
- **RESTful API**: Clean, intuitive API endpoints for easy integration with any frontend.
- **Interactive Dashboard**: Real-time visualizations of cache performance metrics with error handling.
- **Health Monitoring**: Health check endpoints report cache backend status (`redis`/`memory`/`degraded`).

## Getting Started

### Prerequisites

- Docker Engine (Docker Desktop recommended)
- Git
- OpenAI API key (for actual LLM responses)
- 4GB+ RAM recommended (for embedding model)

### 1. Clone the Repository

```bash
cd ~/Downloads/random_devs/prompt-cache-system
```

### 2. Environment Configuration

Create a `.env` file in the project root (see `.env.example`):

```env
OPENAI_API_KEY=sk-proj-your-openai-api-key-here
REDIS_HOST=redis
REDIS_PORT=6379
SIMILARITY_THRESHOLD=0.85
CACHE_SEMANTIC_ENABLED=false
CACHE_VERSION=v1
CACHE_NAMESPACE=prompt-cache
MAX_FALLBACK_ENTRIES=1000
ADMIN_API_KEY=your-secure-admin-key-here
LOG_LEVEL=INFO
FLASK_DEBUG=false
```

> **Note**: Get your OpenAI API key from https://platform.openai.com/api-keys
> Generate a secure random string for `ADMIN_API_KEY` in production.

### 3. Build and Start Services

```bash
# Build and start all services in detached mode
docker-compose up --build -d
```

This starts three services:
- **Redis** (internal only, port 6379) - container: `prompt-cache-redis`
- **API Server** on host port **5000** - container: `prompt-cache-api`
- **Metrics Dashboard** on host port **8000** - container: `prompt-cache-dashboard`

### 4. Verify Installation

```bash
# Check API health (reports cache backend)
curl -s http://localhost:5000/health
# Expected: {"status":"healthy","service":"prompt-cache-api","cache":"redis"}

# Check Dashboard health
curl -s http://localhost:8000/api/health
# Expected: {"status":"ok","cache":"redis"}
```

### 5. Test the API

Submit your first prompt:

```bash
curl -X POST http://localhost:5000/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Explain quantum computing in simple terms","model":"gpt-3.5-turbo","max_tokens":100,"temperature":0.7}'
```

Expected response (cache miss):
```json
{
  "cached": false,
  "response": "[LLM response about quantum computing]",
  "similarity_score": 0.0,
  "tokens_saved": 0,
  "cost_saved": 0.0,
  "cache_age_seconds": 0
}
```

Submit the **exact same prompt with same settings** to test exact-match caching:

```bash
curl -X POST http://localhost:5000/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Explain quantum computing in simple terms","model":"gpt-3.5-turbo","max_tokens":100,"temperature":0.7}'
```

Expected response (exact cache hit):
```json
{
  "cached": true,
  "response": "[Same LLM response as before]",
  "similarity_score": 1.0,
  "tokens_saved": 45,
  "cost_saved": 0.000068,
  "cache_age_seconds": 12
}
```

**Different settings = cache miss** (even for identical prompt):
```bash
# Different max_tokens -> miss
curl -X POST http://localhost:5000/prompt \
  -d '{"prompt":"Explain quantum computing in simple terms","model":"gpt-3.5-turbo","max_tokens":200,"temperature":0.7}'
```

### 6. Enable Semantic Matching (Opt-In)

To allow semantically similar prompts to hit the cache:

```bash
# In .env or docker-compose.yml:
CACHE_SEMANTIC_ENABLED=true
```

Then similar prompts with **same generation settings** can hit:
```bash
curl -X POST http://localhost:5000/prompt \
  -d '{"prompt":"Can you explain quantum computing simply?","model":"gpt-3.5-turbo","max_tokens":100,"temperature":0.7}'
```

### 7. Admin Operations

Clear cache (requires `X-Admin-Key` header matching `ADMIN_API_KEY`):

```bash
curl -X POST http://localhost:5000/cache/clear \
  -H "X-Admin-Key: your-secure-admin-key-here"
```

- Returns `503` if `ADMIN_API_KEY` not configured
- Returns `403` if key is invalid
- Returns `200` on success
- Only deletes `prompt-cache:v1:*` keys (preserves foreign Redis keys)

### 8. View the Metrics Dashboard

Open http://localhost:8000

Real-time display of:
- Total requests, cache hits, misses, hit rate
- Total tokens saved, cost saved, cached prompts, average similarity
- Live updating charts (doughnut + horizontal bar)
- Connection error banner after repeated fetch failures

## API Endpoints Reference

### POST `/prompt`
Process a prompt with caching.

**Request:**
```json
{
  "prompt": "Your prompt text",
  "model": "gpt-3.5-turbo",
  "max_tokens": 100,
  "temperature": 0.7
}
```

**Response:**
```json
{
  "cached": boolean,
  "response": "LLM response text",
  "similarity_score": 0.0-1.0,
  "tokens_saved": integer,
  "cost_saved": float,
  "cache_age_seconds": integer
}
```

### GET `/metrics`
Get comprehensive cache metrics.

**Response:**
```json
{
  "total_requests": integer,
  "cache_hits": integer,
  "cache_misses": integer,
  "hit_rate": float,
  "total_tokens_saved": integer,
  "total_cost_saved": float,
  "avg_similarity": float,
  "cached_prompts": integer
}
```

### GET `/health`
Health check for API service.

**Response:**
```json
{
  "status": "healthy|degraded",
  "service": "prompt-cache-api",
  "cache": "redis|memory"
}
```

### POST `/cache/clear`
Administrative endpoint to clear all cached data. Requires `X-Admin-Key` header.

**Response:**
```json
{ "message": "Cache cleared" }
```

### GET `/cached-prompts`
List cached prompts (admin/debug).

### GET `/recent-activity` & `/chart-history`
Dashboard support endpoints.

## Configuration

All configuration via environment variables (see `.env.example`):

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | Your OpenAI API key | **(Required)** |
| `REDIS_HOST` | Redis server hostname | `redis` |
| `REDIS_PORT` | Redis server port | `6379` |
| `SIMILARITY_THRESHOLD` | Cosine similarity threshold (0.0-1.0) | `0.85` |
| `CACHE_SEMANTIC_ENABLED` | Enable semantic matching | `false` |
| `CACHE_VERSION` | Cache key version | `v1` |
| `CACHE_NAMESPACE` | Redis key namespace | `prompt-cache` |
| `MAX_FALLBACK_ENTRIES` | Max in-memory fallback entries | `1000` |
| `ADMIN_API_KEY` | Admin key for `/cache/clear` | **(Required for admin)** |
| `LOG_LEVEL` | Logging level | `INFO` |
| `FLASK_DEBUG` | Enable Flask debug mode | `false` |

## Cache Correctness Guarantees

- **Exact matching by default**: `CACHE_SEMANTIC_ENABLED=false` (default)
- **Generation settings isolation**: Prompt + model + `max_tokens` + temperature form cache key
- **Semantic opt-in**: Only same-settings entries considered for similarity search
- **No `KEYS`/`FLUSHDB`**: Uses `SCAN` for iteration and deletion
- **Bounded fallback**: LRU eviction at `MAX_FALLBACK_ENTRIES`
- **Namespaced versioned keys**: `prompt-cache:v1:cache:<hash>`, `prompt-cache:v1:embeddings:<hash>`
- **Pipelined writes**: Atomic Redis operations for cache storage

## Development & Testing

### Running Tests

```bash
# Install test dependencies
pip install -r requirements-dev.txt

# Run all tests
python -m pytest tests/ -v

# Run specific test suites
python -m pytest tests/test_cache.py -v
python -m pytest tests/test_api.py -v
python -m pytest tests/test_dashboard.py -v
```

Tests use `fakeredis` and mocked dependencies - no external Redis or OpenAI required.

### Making Changes

1. Edit files in `app/` or `dashboard/`
2. Rebuild: `docker-compose build <service>`
3. Restart: `docker-compose restart <service>`

### Project Structure

```
prompt-cache-system/
├── docker-compose.yml
├── Dockerfile.api
├── Dockerfile.dashboard
├── requirements.txt
├── requirements-dev.txt
├── .env.example
├── .gitignore
├── .dockerignore
├── README.md
├── app/
│   ├── app.py           # FastAPI application
│   ├── cache.py         # Redis cache with exact/semantic lookup
│   ├── config.py        # Configuration
│   ├── embeddings.py    # Embedding service (lazy-loaded)
│   └── models.py        # Pydantic models
├── dashboard/
│   ├── dashboard.py     # Flask application
│   └── static/
│       ├── index.html
│       ├── style.css
│       └── script.js
└── tests/
    ├── conftest.py
    ├── test_cache.py
    ├── test_api.py
    └── test_dashboard.py
```

## Production Recommendations

1. **Security**: Set strong `ADMIN_API_KEY`, restrict CORS origins, use secrets management
2. **Reliability**: Enable Redis AOF persistence, configure health checks, add circuit breakers
3. **Monitoring**: Add structured logging, alert on low hit rates or high error rates
4. **Performance**: Tune `SIMILARITY_THRESHOLD`, consider ANN for large caches
5. **Cost**: Monitor actual vs estimated savings, adjust TTL as needed

## License

Open-source software. Free to modify, extend, and deploy.

## Acknowledgements

- [FastAPI](https://fastapi.tiangolo.com/)
- [Redis](https://redis.io/)
- [sentence-transformers](https://www.sbert.net/)
- [Flask](https://flask.palletsprojects.com/)
- [Chart.js](https://www.chartjs.org/)
- Docker