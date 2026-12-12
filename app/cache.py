import redis
import json
import logging
from typing import Optional, List, Tuple, Dict
from datetime import datetime
from hashlib import sha256
from config import config
from embeddings import EmbeddingService

logger = logging.getLogger(__name__)

class PromptCache:
    def __init__(self):
        """Initialize Redis connection and embedding service with fallback to in-memory cache"""
        self.embeddings = EmbeddingService()
        self.threshold = config.SIMILARITY_THRESHOLD
        self.use_redis = False
        self.fallback_data: Dict[str, dict] = {}  # prompt_hash -> cache_data
        self.fallback_embeddings: Dict[str, List[float]] = {}  # prompt_hash -> embedding
        self.fallback_metrics = {
            "total_requests": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "tokens_saved": 0,
            "cost_saved": 0.0
        }
        self.fallback_timestamps: Dict[str, float] = {}  # prompt_hash -> timestamp
        # For recent activity tracking
        self.fallback_recent_activity: List[dict] = []  # List of recent activities
        # For chart history tracking
        self.fallback_chart_history = {
            "timestamps": [],
            "hits": [],
            "misses": []
        }

        # Try to connect to Redis
        try:
            self.redis = redis.Redis(
                host=config.REDIS_HOST,
                port=config.REDIS_PORT,
                decode_responses=True
            )
            self.redis.ping()
            self.use_redis = True
            logger.info("Connected to Redis")
        except Exception as e:
            logger.warning(f"Failed to connect to Redis: {e}. Falling back to in-memory cache.")
            self.use_redis = False

    def get_prompt_hash(self, prompt: str) -> str:
        """Generate hash for a prompt"""
        return sha256(prompt.encode()).hexdigest()[:16]

    def store_prompt(self, prompt: str, response: str, model: str, tokens_used: int, cost: float, embedding: List[float]):
        """Stores prompt, response, and embedding in Redis or fallback"""
        prompt_hash = self.get_prompt_hash(prompt)

        cache_data = {
            "prompt": prompt,
            "response": response,
            "model": model,
            "tokens_used": tokens_used,
            "cost": cost,
            "embedding": json.dumps(embedding),
            "created_at": datetime.utcnow().isoformat(),
            "hits": 0
        }

        if self.use_redis:
            # Store in Redis
            cache_key = f"cache:{prompt_hash}"
            self.redis.hset(cache_key, mapping=cache_data)
            self.redis.expire(cache_key, config.CACHE_TTL)

            # Add to embeddings set for similarity search
            embedding_key = f"embeddings:{prompt_hash}"
            self.redis.set(embedding_key, json.dumps(embedding))
            self.redis.expire(embedding_key, config.CACHE_TTL)

            # Track in sorted set for analytics
            self.redis.zadd("cache:timestamps", {prompt_hash: datetime.utcnow().timestamp()})
        else:
            # Fallback to in-memory
            self.fallback_data[prompt_hash] = cache_data
            self.fallback_embeddings[prompt_hash] = embedding
            self.fallback_timestamps[prompt_hash] = datetime.utcnow().timestamp()

            # Track recent activity (cache hit simulation would update this elsewhere)
            # For now, we'll track stores as potential cache misses initially
            activity_entry = {
                "id": prompt_hash,
                "prompt": prompt,
                "isHit": False,
                "score": 0.0,
                "time": "Just now",
                "tokens": tokens_used,
                "cost": cost
            }
            self.fallback_recent_activity.insert(0, activity_entry)
            # Keep only last 50 activities
            if len(self.fallback_recent_activity) > 50:
                self.fallback_recent_activity = self.fallback_recent_activity[:50]

            # Update chart history (simplified - just add to hits/misses based on if it would be a hit)
            # For store, we assume it's a new entry so it would be a miss initially
            current_time = datetime.utcnow().strftime("%H:%M")
            self.fallback_chart_history["timestamps"].append(current_time)
            self.fallback_chart_history["hits"].append(0)  # New store is not a hit yet
            self.fallback_chart_history["misses"].append(1)  # But it represents a potential miss
            # Keep only last 24 entries for chart
            if len(self.fallback_chart_history["timestamps"]) > 24:
                self.fallback_chart_history["timestamps"] = self.fallback_chart_history["timestamps"][-24:]
                self.fallback_chart_history["hits"] = self.fallback_chart_history["hits"][-24:]
                self.fallback_chart_history["misses"] = self.fallback_chart_history["misses"][-24:]

            # Optionally, limit the size of fallback cache to prevent memory issues
            # For simplicity, we'll keep it unbounded for now, but in production you might want to evict old entries.

        logger.info(f"Stored prompt cache: {prompt_hash} (using {'Redis' if self.use_redis else 'fallback'})")
        return prompt_hash

    def find_similar_cached(self, prompt: str) -> Optional[Tuple[str, dict, float]]:
        """Find similar cached prompt using embeddings"""
        # Get embedding for current prompt
        current_embedding = self.embeddings.embed(prompt)

        if self.use_redis:
            # Get all cached embeddings from Redis
            embedding_keys = self.redis.keys("embeddings:*")

            if not embedding_keys:
                return None

            candidates = []
            for key in embedding_keys:
                embedding_data = self.redis.get(key)
                if embedding_data:
                    candidates.append((key, json.loads(embedding_data)))

            # Find similar embeddings
            similar = self.embeddings.find_similar(current_embedding, candidates, self.threshold)

            if similar:
                best_key, similarity_score = similar[0]
                prompt_hash = best_key.replace("embeddings:", "")
                cache_key = f"cache:{prompt_hash}"

                # Get cached data
                cached_data = self.redis.hgetall(cache_key)
                if cached_data:
                    return (prompt_hash, cached_data, similarity_score)

            return None
        else:
            # Fallback: use in-memory embeddings
            if not self.fallback_embeddings:
                return None

            candidates = list(self.fallback_embeddings.items())
            similar = self.embeddings.find_similar(current_embedding, candidates, self.threshold)

            if similar:
                best_key, similarity_score = similar[0]
                prompt_hash = best_key
                cached_data = self.fallback_data.get(prompt_hash)
                if cached_data:
                    return (prompt_hash, cached_data, similarity_score)

            return None

    def increment_cache_hit(self, prompt_hash: str):
        """Increment hit count for cached prompt"""
        if self.use_redis:
            cache_key = f"cache:{prompt_hash}"
            self.redis.hincrby(cache_key, "hits", 1)
        else:
            if prompt_hash in self.fallback_data:
                self.fallback_data[prompt_hash]["hits"] = self.fallback_data[prompt_hash].get("hits", 0) + 1
                # Update recent activity to mark as hit
                for activity in self.fallback_recent_activity:
                    if activity["id"] == prompt_hash:
                        activity["isHit"] = True
                        activity["score"] = 0.95  # Simulated high similarity score
                        break
                # Update chart history - increment hits for the most recent timestamp
                if self.fallback_chart_history["hits"]:
                    self.fallback_chart_history["hits"][-1] += 1
                    self.fallback_chart_history["misses"][-1] = max(0, self.fallback_chart_history["misses"][-1] - 1)

    def get_metrics(self) -> dict:
        """Get cache metrics"""
        if self.use_redis:
            total_requests = int(self.redis.get("metrics:total_requests") or 0)
            cache_hits = int(self.redis.get("metrics:cache_hits") or 0)
            cache_misses = int(self.redis.get("metrics:cache_misses") or 0)
            total_tokens_saved = int(self.redis.get("metrics:tokens_saved") or 0)
            total_cost_saved = float(self.redis.get("metrics:cost_saved") or 0)
            cached_prompts = self.redis.dbsize()  # Approximate count of cached prompts

            hit_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0

            return {
                "total_requests": total_requests,
                "cache_hits": cache_hits,
                "cache_misses": cache_misses,
                "hit_rate": round(hit_rate, 2),
                "total_tokens_saved": total_tokens_saved,
                "total_cost_saved": round(total_cost_saved, 4),
                "cached_prompts": cached_prompts
            }
        else:
            # Return fallback metrics
            total_requests = self.fallback_metrics["total_requests"]
            cache_hits = self.fallback_metrics["cache_hits"]
            hit_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0
            return {
                "total_requests": total_requests,
                "cache_hits": cache_hits,
                "cache_misses": self.fallback_metrics["cache_misses"],
                "hit_rate": round(hit_rate, 2),
                "total_tokens_saved": self.fallback_metrics["tokens_saved"],
                "total_cost_saved": round(self.fallback_metrics["cost_saved"], 4),
                "cached_prompts": len(self.fallback_data)
            }

    def record_cache_hit(self, tokens_saved: int, cost_saved: float):
        """Record a cache hit in metrics"""
        if self.use_redis:
            self.redis.incr("metrics:total_requests")
            self.redis.incr("metrics:cache_hits")
            self.redis.incrby("metrics:tokens_saved", tokens_saved)
            self.redis.incrbyfloat("metrics:cost_saved", cost_saved)
        else:
            self.fallback_metrics["total_requests"] += 1
            self.fallback_metrics["cache_hits"] += 1
            self.fallback_metrics["tokens_saved"] += tokens_saved
            self.fallback_metrics["cost_saved"] += cost_saved

    def record_cache_miss(self, tokens_used: int):
        """Record a cache miss in metrics"""
        if self.use_redis:
            self.redis.incr("metrics:total_requests")
            self.redis.incr("metrics:cache_misses")
        else:
            self.fallback_metrics["total_requests"] += 1
            self.fallback_metrics["cache_misses"] += 1

    def clear_all(self):
        """Clear all cache (use with caution)"""
        if self.use_redis:
            self.redis.flushdb()
            logger.warning("All cache cleared")
        else:
            self.fallback_data.clear()
            self.fallback_embeddings.clear()
            self.fallback_timestamps.clear()
            self.fallback_metrics = {
                "total_requests": 0,
                "cache_hits": 0,
                "cache_misses": 0,
                "tokens_saved": 0,
                "cost_saved": 0.0
            }
            self.fallback_recent_activity = []
            self.fallback_chart_history = {
                "timestamps": [],
                "hits": [],
                "misses": []
            }
            logger.warning("All fallback cache cleared")