# Smart Prompt Caching System

A production-ready system to cache LLM prompts and responses using Redis, detect similar prompts via embeddings, and track cost savings in real-time.

## Architecture Overview

```
┌─────────────────┐    ┌──────────────────┐    ┌────────────────────┐    ┌─────────────────────┐
│   Gemini UI     │    │   FastAPI API    │    │    Redis Cache     │    │  Metrics Dashboard  │
│ (Handled by     │───▶│ (Prompt Processing│◀───▶│ (Embeddings,       │◀───│   (Flask + Chart.js)│
│  Gemini -       │    │  & Caching Logic)│    │  Responses, Metrics)│    │                     │
│  Not in this    │    │                  │    │                     │    │                     │
│   Repo)         │    │                  │    │                     │    │                     │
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

1. **API Server (FastAPI)** - Handles prompt submission, caching logic, and LLM integration with automatic fallback to mock LLM when API credits are unavailable
2. **Embedding Service** - Uses sentence-transformers/all-MiniLM-L6-v2 to convert prompts to vector embeddings for similarity detection
3. **Redis Cache** - Stores prompt embeddings, LLM responses, and real-time metrics with automatic expiration
4. **Metrics Dashboard** - Flask-based UI with Chart.js for real-time monitoring of cache performance

## Key Features

- **Semantic Similarity Caching**: Detects semantically similar prompts using cosine similarity on embeddings (configurable threshold, default 0.85)
- **Real-time Metrics Tracking**: Monitors cache hits/misses, token savings, and cost savings in real-time
- **LLM Provider Agnostic**: Designed for OpenAI but adaptable to other LLMs (currently includes fallback to mock responses for testing)
- **Dockerized Deployment**: Fully containerized with docker-compose for consistent deployment across environments
- **Fault Tolerant**: Graceful degradation to mock LLM when external API is unavailable or rate-limited
- **RESTful API**: Clean, intuitive API endpoints for easy integration with any frontend
- **Interactive Dashboard**: Real-time visualizations of cache performance metrics
- **Health Monitoring**: Health check endpoints for all services

## Getting Started

### Prerequisites

- Docker Engine (Docker Desktop recommended)
- Git
- OpenAI API key (for actual LLM responses; system works with mock responses if unavailable)
- 4GB+ RAM recommended (for embedding model)

### 1. Clone the Repository

```bash
# Navigate to your desired directory
cd ~/Downloads/random_devs

# The prompt-cache-system directory should already exist from previous work
# If not, create it:
mkdir -p prompt-cache-system
cd prompt-cache-system
```

### 2. Environment Configuration

Create a `.env` file in the project root with your OpenAI API key:

```env
OPENAI_API_KEY=sk-proj-your-openai-api-key-here
REDIS_HOST=redis
REDIS_PORT=6379
SIMILARITY_THRESHOLD=0.85
LOG_LEVEL=INFO
```

> **Note**: Get your OpenAI API key from https://platform.openai.com/api-keys
> The system will automatically fall back to mock responses if the API key is invalid, missing, or if you've exhausted your credits.

### 3. Build and Start Services

```bash
# Build and start all services in detached mode
docker-compose up --build -d

# To see logs in real-time (optional):
# docker-compose logs -f
```

This will start three services:
- **Redis** on port 6379 (container: `prompt-cache-redis`)
- **API Server** on port 5001 (mapped from container port 5000) (container: `prompt-cache-api`)
- **Metrics Dashboard** on port 8000 (container: `prompt-cache-dashboard`)

### 4. Verify Installation

Check that all services are healthy:

```bash
# Check Redis health
docker logs prompt-cache-redis | grep "Ready to accept connections"

# Check API health
curl -s http://localhost:5001/health
# Expected: {"status":"healthy","service":"prompt-cache-api"}

# Check Dashboard health
curl -s http://localhost:8000/api/health
# Expected: {"status":"ok"}
```

### 5. Test the API

Submit your first prompt:

```bash
curl -X POST http://localhost:5001/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Explain quantum computing in simple terms","model":"gpt-3.5-turbo","max_tokens":100,"temperature":0.7}'
```

Expected response (first time will be a cache miss):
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

Submit a similar prompt to test caching:

```bash
curl -X POST http://localhost:5001/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Can you explain quantum computing simply?","model":"gpt-3.5-turbo","max_tokens":100,"temperature":0.7}'
```

Expected response (should be a cache hit):
```json
{
  "cached": true,
  "response": "[Same LLM response as before]",
  "similarity_score": 0.89,  // Will vary based on actual similarity
  "tokens_saved": 45,         // Tokens from the cached response
  "cost_saved": 0.000068,     // Cost savings based on OpenAI pricing
  "cache_age_seconds": 12     // Seconds since the original was cached
}
```

### 6. View the Metrics Dashboard

Open your web browser to: http://localhost:8000

You'll see a real-time dashboard displaying:
- Total requests, cache hits, and misses
- Hit rate percentage
- Total tokens and cost savings
- Number of cached prompts
- Live updating charts

### 7. API Endpoints Reference

#### POST `/prompt`
Process a prompt with caching and similarity detection.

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

#### GET `/metrics`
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
  "avg_similarity": float
}
```

#### GET `/health`
Health check for API service.

**Response:**
```json
{
  "status": "healthy",
  "service": "prompt-cache-api"
}
```

#### POST `/cache/clear`
Administrative endpoint to clear all cached data.

**Response:**
```json
{
  "message": "Cache cleared"
}
```

### 8. How It Works

#### Prompt Processing Flow
1. **Embedding Generation**: When a prompt arrives, the API generates a 384-dimensional embedding using the `all-MiniLM-L6-v2` sentence-transformers model
2. **Similarity Search**: The system searches Redis for existing embeddings with cosine similarity above the threshold (default 0.85)
3. **Cache Hit**: If similar prompt found, returns cached LLM response with metadata
4. **Cache Miss**: If no similar prompt found:
   - Calls the configured LLM (OpenAI by default)
   - Falls back to mock LLM if API is unavailable/rate-limited
   - Stores the prompt embedding, response, and metadata in Redis
   - Returns the response with cache miss indicators

#### Similarity Algorithm
- Uses cosine similarity between normalized embedding vectors
- Threshold of 0.85 means prompts must be 85%+ similar in vector space to count as a hit
- This balances between catching truly similar prompts while avoiding false positives
- The `all-MiniLM-L6-v2` model provides good semantic understanding for general text

#### Metrics Collection
- Tracks every request as hit or miss
- Calculates token savings based on cached response length
- Estimates cost savings using OpenAI pricing ($0.0015 per 1K tokens for gpt-3.5-turbo)
- Stores all metrics in Redis with atomic increments for accuracy
- Dashboard polls Redis every 2 seconds for real-time updates

### 9. Project Structure

```
prompt-cache-system/
├── docker-compose.yml              # Docker Compose configuration
├── Dockerfile.api                  # API service Dockerfile
├── Dockerfile.dashboard            # Dashboard service Dockerfile
├── requirements.txt                # API Python dependencies
├── dashboard/requirements.txt      # Dashboard Python dependencies
├── README.md                       # This file
├── .env                            # Environment variables (create this)
├── app/                            # API source code
│   ├── app.py                      # FastAPI application
│   ├── cache.py                    # Redis cache interface
│   ├── config.py                   # Configuration management
│   ├── embeddings.py               # Embedding generation service
│   └── models.py                   # Pydantic data models
└── dashboard/                      # Dashboard source code
    ├── dashboard.py                # Flask application
    └── static/                     # Frontend assets
        ├── index.html              # Dashboard UI
        ├── style.css               # Styling (dark theme, responsive)
        └── script.js               # Interactivity & charts (Chart.js)
```

### 10. Configuration

All configuration is managed through environment variables in `.env`:

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | Your OpenAI API key | (Required) |
| `REDIS_HOST` | Redis server hostname | `redis` |
| `REDIS_PORT` | Redis server port | `6379` |
| `SIMILARITY_THRESHOLD` | Similarity threshold for cache hits (0.0-1.0) | `0.85` |
| `LOG_LEVEL` | Logging level (DEBUG, INFO, WARNING, ERROR) | `INFO` |

### 11. Development & Testing

#### Making Changes to the API
1. Edit files in the `app/` directory
2. Restart the API service: `docker-compose restart api`
3. Test changes using curl or your Gemini UI

#### Making Changes to the Dashboard
1. Edit files in the `dashboard/` directory
2. Restart the dashboard: `docker-compose restart dashboard`
3. View changes at http://localhost:8000

#### Rebuilding Services
```bash
# Rebuild all services
docker-compose build

# Or rebuild specific service
docker-compose build api

# Start with fresh build
docker-compose up --build -d
```

### 12. Troubleshooting

#### Service Not Starting
```bash
# Check service logs
docker logs prompt-cache-api
docker logs prompt-cache-dashboard
docker logs prompt-cache-redis

# Check if services are running
docker ps

# Check port availability
netstat -tulpn | grep :5001
netstat -tulpn | grep :8000
```

#### Redis Connection Issues
```bash
# Test Redis connection from within API container
docker exec prompt-cache-api redis-cli -h redis -p 6379 ping

# Check Redis logs
docker logs prompt-cache-redis

# Verify Docker network
docker network inspect prompt-cache-system_cache-network
```

#### API Key Issues
```bash
# Verify your API key is set correctly
cat .env | grep OPENAI_API_KEY

# Test with a simple request (will fall back to mock if key invalid)
curl -X POST http://localhost:5001/prompt -H "Content-Type: application/json" -d '{"prompt":"test","model":"gpt-3.5-turbo"}'
```

#### Dependency Conflicts
```bash
# If you encounter import errors, try rebuilding with no cache
docker-compose build --no-cache
docker-compose up -d
```

### 13. Performance Characteristics

- **Embedding Generation**: ~100-200ms per prompt (CPU-based)
- **Similarity Search**: <10ms (Redis vector search via brute force comparison)
- **Cache Hit Response**: <50ms total (excluding embedding generation)
- **Cache Miss Response**: Depends on LLM latency + embedding generation
- **Memory Usage**: ~1-2GB for API service (includes embedding model), ~100MB for Redis, ~50MB for dashboard
- **Scalability**: Can run multiple API instances behind a load balancer (shares Redis cache)

### 14. Production Recommendations

For production deployments, consider:

1. **Security**:
   - Add authentication middleware to API endpoints
   - Use API keys or JWT tokens for client authentication
   - Restrict Docker daemon access

2. **Reliability**:
   - Set up Redis persistence (AOF or RDB snapshots)
   - Add health checks and restart policies
   - Implement circuit breaker for LLM API calls

3. **Monitoring**:
   - Add detailed request logging
   - Set up alerts for high error rates or low hit rates
   - Monitor container resource usage

4. **Performance**:
   - Tune similarity threshold based on your specific use case
   - Consider approximate nearest neighbor search for large caches
   - Implement response compression for large LLM outputs

5. **Cost Optimization**:
   - Adjust similarity threshold to balance hit rate vs relevance
   - Set appropriate TTL values for cached entries
   - Monitor actual vs estimated cost savings

### 15. License

This smart prompt caching system is provided as open-source software. Feel free to modify, extend, and deploy it for your LLM applications.

### 16. Acknowledgements

Built using:
- [FastAPI](https://fastapi.tiangolo.com/) - Modern, fast web framework for Python
- [Redis](https://redis.io/) - In-memory data structure store
- [sentence-transformers](https://www.sbert.net/) - State-of-the-art sentence embeddings
- [Flask](https://flask.palletsprojects.com/) - Lightweight WSGI web application framework
- [Chart.js](https://www.chartjs.org/) - Simple yet flexible JavaScript charting
- Docker - Containerization platform

Special thanks to the open-source community for making these excellent tools available.

hermes --resume 20260921\_165348\_9e224e

To continue this session, run codex resume 01a0c3b3-dfc6-7150-96f8-8bbbc904855e