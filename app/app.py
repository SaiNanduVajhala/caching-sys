from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from models import PromptRequest, CacheHit, MetricsResponse
from cache import PromptCache
from config import config
from openai import OpenAI
import logging
import time
import json
from datetime import datetime
import httpx

# Monkey patch to remove 'proxies' argument from httpx.Client.__init__
_original_httpx_client_init = httpx.Client.__init__
def _patched_httpx_client_init(self, *args, **kwargs):
    kwargs.pop('proxies', None)
    return _original_httpx_client_init(self, *args, **kwargs)
httpx.Client.__init__ = _patched_httpx_client_init

logging.basicConfig(level=config.LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI(title="Smart Prompt Cache", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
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

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        if cache.use_redis:
            cache.redis.ping()
        # If using fallback, still consider healthy (service is up)
        return {"status": "healthy", "service": "prompt-cache-api"}
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")

@app.post("/prompt", response_model=CacheHit)
async def process_prompt(request: PromptRequest):
    """
    Process a prompt with caching.

    Returns cached response if similar prompt found above threshold,
    otherwise calls LLM and caches the result.
    """
    try:
        logger.info(f"Processing prompt: {request.prompt[:50]}...")

        # Try to find similar cached prompt
        similar_result = cache.find_similar_cached(request.prompt)

        if similar_result:
            prompt_hash, cached_data, similarity_score = similar_result

            # Increment hit count
            cache.increment_cache_hit(prompt_hash)

            # Calculate savings
            cached_tokens = int(cached_data.get("tokens_used", 0))
            # Savings are attributed to the model that generated the cached response.
            model = cached_data.get("model", request.model)
            cost_rate = COST_PER_1K_TOKENS.get(model, 0.0015)
            cost_saved = (cached_tokens / 1000) * cost_rate
            tokens_saved = cached_tokens

            # Record metrics
            cache.record_cache_hit(tokens_saved, cost_saved)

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
                )
            )

        # Cache miss - call the real LLM. No mock response is created at runtime.
        logger.info("Cache miss, calling LLM...")
        started_at = time.perf_counter()
        completion = openai_client.chat.completions.create(
            model=request.model,
            messages=[{"role": "user", "content": request.prompt}],
            max_tokens=request.max_tokens,
            temperature=request.temperature,
        )
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)

        if not completion.choices:
            raise RuntimeError("OpenAI returned no completion choices")

        llm_response = completion.choices[0].message.content or ""
        if completion.usage is None:
            # OpenAI normally returns usage; keep real accounting explicit.
            logger.warning("OpenAI response did not include usage data")
            tokens_used = 0
        else:
            tokens_used = completion.usage.prompt_tokens + completion.usage.completion_tokens
        cost = (tokens_used / 1000) * COST_PER_1K_TOKENS.get(request.model, 0.0015)

        logger.info(f"OpenAI call completed in {elapsed_ms} ms")

        # Get embedding and store in cache
        embedding = cache.embeddings.embed(request.prompt)
        cache.store_prompt(request.prompt, llm_response, request.model, tokens_used, cost, embedding)

        # Record metrics
        cache.record_cache_miss(tokens_used)

        return CacheHit(
            cached=False,
            response=llm_response,
            similarity_score=0.0,
            tokens_saved=0,
            cost_saved=0.0,
            cache_age_seconds=0
        )

    except Exception as e:
        logger.error(f"Error processing prompt: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    """Get cache metrics and statistics"""
    try:
        metrics = cache.get_metrics()
            # Calculate average similarity (we don't store this directly, so we'll set to 0 for now)
        # In a more advanced version, we could track similarity scores of hits
        metrics["avg_similarity"] = 0.0
        return MetricsResponse(**metrics)
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/cache/clear")
async def clear_cache():
    """Clear all cache (admin endpoint)"""
    try:
        cache.clear_all()
        return {"message": "Cache cleared"}
    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/cached-prompts")
async def get_cached_prompts():
    """Get list of cached prompts"""
    try:
        prompts = []
        if cache.use_redis:
            # TODO: Implement Redis version if needed
            # For now, return empty list when using Redis (since we are in fallback mode mostly)
            pass
        else:
            for prompt_hash, data in cache.fallback_data.items():
                prompts.append({
                    "id": prompt_hash,
                    "prompt": data.get("prompt", ""),
                    "hits": data.get("hits", 0),
                    "tokens": data.get("tokens_used", 0),
                    "model": data.get("model", ""),
                    "createdAt": data.get("created_at", "")
                })
        # Sort by hits descending
        prompts.sort(key=lambda x: x["hits"], reverse=True)
        return prompts
    except Exception as e:
        logger.error(f"Error getting cached prompts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/recent-activity")
async def get_recent_activity():
    """Get recent prompt activity"""
    try:
        if cache.use_redis:
            # TODO: Implement Redis version if needed
            # For now, return empty list when using Redis (since we are in fallback mode mostly)
            return []
        else:
            return cache.fallback_recent_activity
    except Exception as e:
        logger.error(f"Error getting recent activity: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/chart-history")
async def get_chart_history():
    """Get chart history for trends"""
    try:
        if cache.use_redis:
            # TODO: Implement Redis version if needed
            # For now, return empty structure when using Redis (since we are in fallback mode mostly)
            return {
                "timestamps": [],
                "hits": [],
                "misses": []
            }
        else:
            return cache.fallback_chart_history
    except Exception as e:
        logger.error(f"Error getting chart history: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5002)
