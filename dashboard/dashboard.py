from flask import Flask, render_template, jsonify
import redis
import os
import requests
import logging

app = Flask(__name__, template_folder='.')
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Redis connection
redis_host = os.getenv("REDIS_HOST", "localhost")
redis_port = int(os.getenv("REDIS_PORT", 6379))
redis_client = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)

@app.route("/")
def index():
    """Dashboard homepage"""
    return render_template("index.html")

@app.route("/api/metrics")
def get_metrics():
    """Get real-time metrics"""
    try:
        total_requests = int(redis_client.get("metrics:total_requests") or 0)
        cache_hits = int(redis_client.get("metrics:cache_hits") or 0)
        cache_misses = int(redis_client.get("metrics:cache_misses") or 0)
        total_tokens_saved = int(redis_client.get("metrics:tokens_saved") or 0)
        total_cost_saved = float(redis_client.get("metrics:cost_saved") or 0)

        hit_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0

        return jsonify({
            "total_requests": total_requests,
            "cache_hits": cache_hits,
            "cache_misses": cache_misses,
            "hit_rate": round(hit_rate, 2),
            "total_tokens_saved": total_tokens_saved,
            "total_cost_saved": round(total_cost_saved, 4),
            "cached_prompts": len(redis_client.keys("cache:*"))
        })
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)