from flask import Flask, render_template, jsonify
import redis
import os
import logging

app = Flask(__name__, template_folder='static', static_folder='static')
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
CACHE_NAMESPACE = os.getenv("CACHE_NAMESPACE", "prompt-cache")
CACHE_VERSION = os.getenv("CACHE_VERSION", "v1")

# Redis connection (lazy initialization)
_redis_client = None


def get_redis_client():
    """Get or create Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client


def _prefix(*parts):
    """Build namespaced Redis key."""
    return ":".join([CACHE_NAMESPACE, CACHE_VERSION, *parts])


@app.route("/")
def index():
    """Dashboard homepage - serves static HTML."""
    return app.send_static_file("index.html")


@app.route("/api/health")
def health():
    """Health check endpoint."""
    try:
        client = get_redis_client()
        client.ping()
        return jsonify({"status": "ok", "cache": "redis"})
    except Exception as e:
        logger.warning(f"Redis health check failed: {e}")
        return jsonify({"status": "degraded", "cache": "memory", "error": "Redis unavailable"}), 200


@app.route("/api/metrics")
def get_metrics():
    """Get real-time metrics from namespaced Redis keys."""
    try:
        client = get_redis_client()

        # Get metrics using namespaced keys
        total_requests = int(client.get(_prefix("metrics", "total_requests")) or 0)
        cache_hits = int(client.get(_prefix("metrics", "cache_hits")) or 0)
        cache_misses = int(client.get(_prefix("metrics", "cache_misses")) or 0)
        total_tokens_saved = int(client.get(_prefix("metrics", "tokens_saved")) or 0)
        total_cost_saved = float(client.get(_prefix("metrics", "cost_saved")) or 0)
        similarity_sum = float(client.get(_prefix("metrics", "similarity_sum")) or 0)
        similarity_count = int(client.get(_prefix("metrics", "similarity_count")) or 0)

        hit_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0
        avg_similarity = (similarity_sum / similarity_count) if similarity_count > 0 else 0.0

        # Count cached prompts using SCAN (not KEYS)
        cached_prompts = 0
        for _ in client.scan_iter(match=_prefix("cache", "*"), count=100):
            cached_prompts += 1

        return jsonify({
            "total_requests": total_requests,
            "cache_hits": cache_hits,
            "cache_misses": cache_misses,
            "hit_rate": round(hit_rate, 2),
            "total_tokens_saved": total_tokens_saved,
            "total_cost_saved": round(total_cost_saved, 4),
            "cached_prompts": cached_prompts,
            "avg_similarity": round(avg_similarity, 4),
        })
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        # Return empty metrics on failure instead of error
        return jsonify({
            "total_requests": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "hit_rate": 0.0,
            "total_tokens_saved": 0,
            "total_cost_saved": 0.0,
            "cached_prompts": 0,
            "avg_similarity": 0.0,
        })


if __name__ == "__main__":
    # Debug mode only when explicitly enabled
    debug_mode = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=8000, debug=debug_mode)