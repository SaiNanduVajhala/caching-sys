from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.models import PromptRequest, CacheHit, MetricsResponse
from app.cache import PromptCache
from app.config import config
from openai import OpenAI
import logging
import time
import json
from datetime import datetime

logging.basicConfig(level=config.LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI(title="Smart Prompt Cache", version="1.0.0")

# CORS middleware - restrict to dashboard origin by default
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Initialize cache
cache = PromptCache()

if not config.OPENAI_API_KEY:
    raise RuntimeError(
        "OPENAI_API_KEY is required. Add it to your .env file or process environment."
    )
openai_client = OpenAI(
    api_key=config.OPENAI_API_KEY,
    timeout=60.0,
    max_retries=2,
)

# Cost model for OpenAI (approximate)
COST_PER_1K_TOKENS = {
    "gpt-3.5-turbo": 0.0015,  # Input tokens
    "gpt-4": 0.03,
}

# Error message mapping - don't expose internal details
ERROR_MESSAGES = {
    "openai": "LLM provider error",
    "redis": "Cache service unavailable",
    "validation": "Invalid request",
    "auth": "Unauthorized",
    "internal": "Internal server error",
}


def _handle_error(e: Exception, context: str = "internal") -> HTTPException:
    """Convert internal exceptions to safe client-facing errors."""
    logger.error(f"{context} error: {e}", exc_info=True)
    detail = ERROR_MESSAGES.get(context, ERROR_MESSAGES["internal"])
    return HTTPException(status_code=500, detail=detail)


@app.get("/health")
def health_check():
    """Health check endpoint - reports cache backend status."""
    try:
        if cache.use_redis:
            cache.redis.ping()
            cache_status = "redis"
        else:
            cache_status = "memory"

        return {
            "status": "healthy" if cache_status == "redis" else "degraded",
            "service": "prompt-cache-api",
            "cache": cache_status,
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")


@app.post("/prompt", response_model=CacheHit)
def process_prompt(request: PromptRequest):
    """
    Process a prompt with caching.

    Returns cached response if exact match found (default),
    or semantic match if CACHE_SEMANTIC_ENABLED=true.
    Otherwise calls LLM and caches the result.
    """
    try:
        logger.info(f"Processing prompt: {request.prompt[:50]}...")

        # Try to find cached response (exact or semantic)
        cached_result = cache.find_cached(
            request.prompt, request.model, request.max_tokens, request.temperature
        )

        if cached_result:
            request_key, cached_data, similarity_score = cached_result

            # Increment hit count
            cache.increment_cache_hit(request_key, similarity_score)

            # Calculate savings
            cached_tokens = int(cached_data.get("tokens_used", 0))
            model = cached_data.get("model", request.model)
            cost_rate = COST_PER_1K_TOKENS.get(model, 0.0015)
            cost_saved = (cached_tokens / 1000) * cost_rate
            tokens_saved = cached_tokens

            # Record metrics with similarity score
            cache.record_cache_hit(tokens_saved, cost_saved, similarity_score)

            logger.info(f"Cache hit! Similarity: {similarity_score:.2f}")

            return CacheHit(
                cached=True,
                response=cached_data.get("response", ""),
                similarity_score=round(similarity_score, 4),
                tokens_saved=tokens_saved,
                cost_saved=round(cost_saved, 6),
                cache_age_seconds=int(
                    (datetime.utcnow() - datetime.fromisoformat(
                        cached_data.get("created_at", datetime.utcnow().isoformat())
                    )).total_seconds()
                ),
            )

        # Cache miss - call the real LLM
        logger.info("Cache miss, calling LLM...")
        started_at = time.perf_counter()
        try:
            completion = openai_client.chat.completions.create(
                model=request.model,
                messages=[{"role": "user", "content": request.prompt}],
                max_tokens=request.max_tokens,
                temperature=request.temperature,
            )
        except Exception as e:
            raise _handle_error(e, "openai")
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)

        if not completion.choices:
            raise _handle_error(RuntimeError("No completion choices"), "openai")

        llm_response = completion.choices[0].message.content or ""
        if completion.usage is None:
            logger.warning("OpenAI response did not include usage data")
            tokens_used = 0
        else:
            tokens_used = completion.usage.prompt_tokens + completion.usage.completion_tokens
        cost = (tokens_used / 1000) * COST_PER_1K_TOKENS.get(request.model, 0.0015)

        logger.info(f"OpenAI call completed in {elapsed_ms} ms")

        # Get embedding and store in cache
        embedding = cache.embeddings.embed(request.prompt)
        cache.store_prompt(
            request.prompt,
            llm_response,
            request.model,
            tokens_used,
            cost,
            embedding,
            request.max_tokens,
            request.temperature,
        )

        # Record metrics
        cache.record_cache_miss(tokens_used)

        return CacheHit(
            cached=False,
            response=llm_response,
            similarity_score=0.0,
            tokens_saved=0,
            cost_saved=0.0,
            cache_age_seconds=0,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise _handle_error(e)


@app.get("/metrics", response_model=MetricsResponse)
def get_metrics():
    """Get cache metrics and statistics."""
    try:
        metrics = cache.get_metrics()
        return MetricsResponse(**metrics)
    except Exception as e:
        raise _handle_error(e, "redis")


@app.post("/cache/clear")
def clear_cache(x_admin_key: str = Header(None)):
    """Clear all cache (admin endpoint - requires X-Admin-Key)."""
    if not config.ADMIN_API_KEY:
        raise HTTPException(status_code=503, detail="Admin endpoint disabled - ADMIN_API_KEY not configured")

    if x_admin_key != config.ADMIN_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid admin key")

    try:
        cache.clear_all()
        return {"message": "Cache cleared"}
    except Exception as e:
        raise _handle_error(e, "redis")


@app.get("/cached-prompts")
def get_cached_prompts():
    """Get list of cached prompts."""
    try:
        prompts = []
        if cache.use_redis:
            # Use SCAN to iterate cache keys
            for key in cache.redis.scan_iter(match=cache._prefix("cache", "*"), count=100):
                data = cache.redis.hgetall(key)
                if data:
                    request_key = key.replace(cache._prefix("cache", ""), "")
                    prompts.append({
                        "id": request_key,
                        "prompt": data.get("prompt", ""),
                        "hits": int(data.get("hits", 0)),
                        "tokens": int(data.get("tokens_used", 0)),
                        "model": data.get("model", ""),
                        "createdAt": data.get("created_at", ""),
                    })
        else:
            for request_key, data in cache.fallback_data.items():
                prompts.append({
                    "id": request_key,
                    "prompt": data.get("prompt", ""),
                    "hits": data.get("hits", 0),
                    "tokens": data.get("tokens_used", 0),
                    "model": data.get("model", ""),
                    "createdAt": data.get("created_at", ""),
                })
        # Sort by hits descending
        prompts.sort(key=lambda x: x["hits"], reverse=True)
        return prompts
    except Exception as e:
        raise _handle_error(e, "redis")


@app.get("/recent-activity")
def get_recent_activity():
    """Get recent prompt activity."""
    try:
        if cache.use_redis:
            # For Redis, we don't track detailed activity in this version
            return []
        else:
            return cache.fallback_recent_activity
    except Exception as e:
        raise _handle_error(e, "redis")


@app.get("/chart-history")
def get_chart_history():
    """Get chart history for trends."""
    try:
        if cache.use_redis:
            # For Redis, return empty structure (can be extended with time-series data)
            return {
                "timestamps": [],
                "hits": [],
                "misses": [],
            }
        else:
            return cache.fallback_chart_history
    except Exception as e:
        raise _handle_error(e, "redis")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)