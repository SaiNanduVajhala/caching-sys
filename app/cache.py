import redis
import json
import logging
from typing import Optional, List, Tuple, Dict
from datetime import datetime
from hashlib import sha256
from collections import OrderedDict

from app.config import config
from app.embeddings import EmbeddingService

logger = logging.getLogger(__name__)


def _make_request_key(prompt: str, model: str, max_tokens: int, temperature: float) -> str:
    """Generate canonical cache key from request parameters."""
    canonical = json.dumps(
        {
            "prompt": prompt,
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return sha256(canonical.encode()).hexdigest()[:16]


def _make_settings_hash(model: str, max_tokens: int, temperature: float) -> str:
    """Generate hash for generation settings to index semantic candidates."""
    canonical = json.dumps(
        {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return sha256(canonical.encode()).hexdigest()[:16]


class PromptCache:
    def __init__(self):
        """Initialize Redis connection and embedding service with fallback to in-memory cache."""
        self.embeddings = EmbeddingService()
        self.threshold = config.SIMILARITY_THRESHOLD
        self.semantic_enabled = config.CACHE_SEMANTIC_ENABLED
        self.max_fallback_entries = config.MAX_FALLBACK_ENTRIES
        self.cache_version = config.CACHE_VERSION
        self.namespace = config.CACHE_NAMESPACE
        self.use_redis = False
        self._settings_hash_cache: Dict[str, str] = {}

        # Fallback in-memory cache with LRU eviction
        self.fallback_data: OrderedDict[str, dict] = OrderedDict()  # request_key -> cache_data
        self.fallback_embeddings: Dict[str, List[float]] = {}  # request_key -> embedding
        self.fallback_metrics = {
            "total_requests": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "tokens_saved": 0,
            "cost_saved": 0.0,
            "similarity_sum": 0.0,
            "similarity_count": 0,
        }
        # For recent activity tracking
        self.fallback_recent_activity: List[dict] = []
        # For chart history tracking
        self.fallback_chart_history = {
            "timestamps": [],
            "hits": [],
            "misses": [],
        }
        # Settings index for semantic candidate filtering (fallback)
        self.fallback_settings_index: Dict[str, set] = {}  # settings_hash -> set of request_keys

        # Try to connect to Redis
        try:
            self.redis = redis.Redis(
                host=config.REDIS_HOST,
                port=config.REDIS_PORT,
                decode_responses=True,
            )
            self.redis.ping()
            self.use_redis = True
            logger.info("Connected to Redis")
        except Exception as e:
            logger.warning(f"Failed to connect to Redis: {e}. Falling back to in-memory cache.")
            self.use_redis = False

    def _prefix(self, *parts: str) -> str:
        """Build a namespaced, versioned Redis key."""
        return ":".join([self.namespace, self.cache_version, *parts])

    def _get_settings_hash(self, model: str, max_tokens: int, temperature: float) -> str:
        """Get or compute settings hash."""
        cache_key = f"{model}:{max_tokens}:{temperature}"
        if cache_key not in self._settings_hash_cache:
            self._settings_hash_cache[cache_key] = _make_settings_hash(model, max_tokens, temperature)
        return self._settings_hash_cache[cache_key]

    def store_prompt(
        self,
        prompt: str,
        response: str,
        model: str,
        tokens_used: int,
        cost: float,
        embedding: List[float],
        max_tokens: int,
        temperature: float,
    ) -> str:
        """Stores prompt, response, and embedding in Redis or fallback with versioned keys."""
        request_key = _make_request_key(prompt, model, max_tokens, temperature)
        settings_hash = self._get_settings_hash(model, max_tokens, temperature)

        cache_data = {
            "prompt": prompt,
            "response": response,
            "model": model,
            "tokens_used": tokens_used,
            "cost": cost,
            "embedding": json.dumps(embedding),
            "created_at": datetime.utcnow().isoformat(),
            "hits": 0,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "settings_hash": settings_hash,
        }

        if self.use_redis:
            pipe = self.redis.pipeline()

            # Main cache entry
            cache_key = self._prefix("cache", request_key)
            pipe.hset(cache_key, mapping=cache_data)
            pipe.expire(cache_key, config.CACHE_TTL)

            # Embedding for similarity search
            embedding_key = self._prefix("embeddings", request_key)
            pipe.set(embedding_key, json.dumps(embedding))
            pipe.expire(embedding_key, config.CACHE_TTL)

            # Settings index for semantic candidate filtering
            settings_index_key = self._prefix("settings_index", settings_hash)
            pipe.sadd(settings_index_key, request_key)
            pipe.expire(settings_index_key, config.CACHE_TTL)

            # Track in sorted set for analytics (optional, for ordering)
            pipe.zadd(self._prefix("timestamps"), {request_key: datetime.utcnow().timestamp()})

            pipe.execute()
        else:
            # Fallback: enforce LRU eviction
            if len(self.fallback_data) >= self.max_fallback_entries:
                # Evict oldest entry (first item in OrderedDict)
                oldest_key = next(iter(self.fallback_data))
                self._evict_fallback_entry(oldest_key)

            self.fallback_data[request_key] = cache_data
            self.fallback_embeddings[request_key] = embedding

            # Update settings index
            if settings_hash not in self.fallback_settings_index:
                self.fallback_settings_index[settings_hash] = set()
            self.fallback_settings_index[settings_hash].add(request_key)

            # Track recent activity
            activity_entry = {
                "id": request_key,
                "prompt": prompt,
                "isHit": False,
                "score": 0.0,
                "time": "Just now",
                "tokens": tokens_used,
                "cost": cost,
            }
            self.fallback_recent_activity.insert(0, activity_entry)
            if len(self.fallback_recent_activity) > 50:
                self.fallback_recent_activity = self.fallback_recent_activity[:50]

            # Update chart history
            current_time = datetime.utcnow().strftime("%H:%M")
            self.fallback_chart_history["timestamps"].append(current_time)
            self.fallback_chart_history["hits"].append(0)
            self.fallback_chart_history["misses"].append(1)
            if len(self.fallback_chart_history["timestamps"]) > 24:
                self.fallback_chart_history["timestamps"] = self.fallback_chart_history["timestamps"][-24:]
                self.fallback_chart_history["hits"] = self.fallback_chart_history["hits"][-24:]
                self.fallback_chart_history["misses"] = self.fallback_chart_history["misses"][-24:]

        logger.info(f"Stored prompt cache: {request_key} (using {'Redis' if self.use_redis else 'fallback'})")
        return request_key

    def _evict_fallback_entry(self, request_key: str) -> None:
        """Evict a single entry from fallback cache and its indexes."""
        if request_key in self.fallback_data:
            # Remove from settings index
            settings_hash = self.fallback_data[request_key].get("settings_hash")
            if settings_hash and settings_hash in self.fallback_settings_index:
                self.fallback_settings_index[settings_hash].discard(request_key)
                if not self.fallback_settings_index[settings_hash]:
                    del self.fallback_settings_index[settings_hash]

            del self.fallback_data[request_key]
            self.fallback_embeddings.pop(request_key, None)

    def find_cached(
        self, prompt: str, model: str, max_tokens: int, temperature: float
    ) -> Optional[Tuple[str, dict, float]]:
        """
        Find cached response for exact request match.
        Returns (request_key, cached_data, similarity_score) where similarity_score is 1.0 for exact match.
        Semantic matching is only attempted if CACHE_SEMANTIC_ENABLED is true and exact match fails.
        """
        request_key = _make_request_key(prompt, model, max_tokens, temperature)

        # Try exact match first
        if self.use_redis:
            cache_key = self._prefix("cache", request_key)
            cached_data = self.redis.hgetall(cache_key)
            if cached_data:
                return (request_key, cached_data, 1.0)
        else:
            if request_key in self.fallback_data:
                return (request_key, self.fallback_data[request_key], 1.0)

        # Exact match failed - try semantic matching if enabled
        if self.semantic_enabled:
            return self._find_semantic_cached(prompt, model, max_tokens, temperature, request_key)

        return None

    def _find_semantic_cached(
        self,
        prompt: str,
        model: str,
        max_tokens: int,
        temperature: float,
        original_request_key: str,
    ) -> Optional[Tuple[str, dict, float]]:
        """Find semantically similar cached prompt restricted by generation settings."""
        current_embedding = self.embeddings.embed(prompt)
        settings_hash = self._get_settings_hash(model, max_tokens, temperature)

        if self.use_redis:
            # Get candidate request keys from settings index
            settings_index_key = self._prefix("settings_index", settings_hash)
            candidate_keys = self.redis.smembers(settings_index_key)

            if not candidate_keys:
                return None

            # Exclude the original request key (already checked for exact match)
            candidate_keys.discard(original_request_key)
            if not candidate_keys:
                return None

            # Fetch embeddings for candidates
            candidates = []
            pipe = self.redis.mget(
                [self._prefix("embeddings", k) for k in candidate_keys]
            )
            for k, emb_data in zip(candidate_keys, pipe):
                if emb_data:
                    candidates.append((k, json.loads(emb_data)))

            similar = self.embeddings.find_similar(current_embedding, candidates, self.threshold)

            if similar:
                best_key, similarity_score = similar[0]
                cache_key = self._prefix("cache", best_key)
                cached_data = self.redis.hgetall(cache_key)
                if cached_data:
                    return (best_key, cached_data, similarity_score)

            return None
        else:
            # Fallback: use in-memory settings index
            candidate_keys = self.fallback_settings_index.get(settings_hash, set())
            candidate_keys.discard(original_request_key)
            if not candidate_keys:
                return None

            candidates = [(k, self.fallback_embeddings[k]) for k in candidate_keys if k in self.fallback_embeddings]
            similar = self.embeddings.find_similar(current_embedding, candidates, self.threshold)

            if similar:
                best_key, similarity_score = similar[0]
                cached_data = self.fallback_data.get(best_key)
                if cached_data:
                    return (best_key, cached_data, similarity_score)

            return None

    def increment_cache_hit(self, request_key: str, similarity_score: float = 1.0):
        """Increment hit count for cached prompt and record similarity for metrics."""
        if self.use_redis:
            cache_key = self._prefix("cache", request_key)
            self.redis.hincrby(cache_key, "hits", 1)
        else:
            if request_key in self.fallback_data:
                self.fallback_data[request_key]["hits"] = self.fallback_data[request_key].get("hits", 0) + 1
                # Move to end for LRU (most recently used)
                self.fallback_data.move_to_end(request_key)
                # Update recent activity to mark as hit
                for activity in self.fallback_recent_activity:
                    if activity["id"] == request_key:
                        activity["isHit"] = True
                        activity["score"] = round(similarity_score, 4)
                        break
                # Update chart history
                if self.fallback_chart_history["hits"]:
                    self.fallback_chart_history["hits"][-1] += 1
                    self.fallback_chart_history["misses"][-1] = max(0, self.fallback_chart_history["misses"][-1] - 1)

    def get_metrics(self) -> dict:
        """Get cache metrics including cached_prompts and avg_similarity."""
        if self.use_redis:
            total_requests = int(self.redis.get(self._prefix("metrics", "total_requests")) or 0)
            cache_hits = int(self.redis.get(self._prefix("metrics", "cache_hits")) or 0)
            cache_misses = int(self.redis.get(self._prefix("metrics", "cache_misses")) or 0)
            total_tokens_saved = int(self.redis.get(self._prefix("metrics", "tokens_saved")) or 0)
            total_cost_saved = float(self.redis.get(self._prefix("metrics", "cost_saved")) or 0)
            similarity_sum = float(self.redis.get(self._prefix("metrics", "similarity_sum")) or 0)
            similarity_count = int(self.redis.get(self._prefix("metrics", "similarity_count")) or 0)

            # Count cached prompts using SCAN (not KEYS)
            cached_prompts = 0
            for _ in self.redis.scan_iter(match=self._prefix("cache", "*"), count=100):
                cached_prompts += 1

            hit_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0
            avg_similarity = (similarity_sum / similarity_count) if similarity_count > 0 else 0.0

            return {
                "total_requests": total_requests,
                "cache_hits": cache_hits,
                "cache_misses": cache_misses,
                "hit_rate": round(hit_rate, 2),
                "total_tokens_saved": total_tokens_saved,
                "total_cost_saved": round(total_cost_saved, 4),
                "cached_prompts": cached_prompts,
                "avg_similarity": round(avg_similarity, 4),
            }
        else:
            # Return fallback metrics
            total_requests = self.fallback_metrics["total_requests"]
            cache_hits = self.fallback_metrics["cache_hits"]
            hit_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0
            similarity_sum = self.fallback_metrics["similarity_sum"]
            similarity_count = self.fallback_metrics["similarity_count"]
            avg_similarity = (similarity_sum / similarity_count) if similarity_count > 0 else 0.0

            return {
                "total_requests": total_requests,
                "cache_hits": cache_hits,
                "cache_misses": self.fallback_metrics["cache_misses"],
                "hit_rate": round(hit_rate, 2),
                "total_tokens_saved": self.fallback_metrics["tokens_saved"],
                "total_cost_saved": round(self.fallback_metrics["cost_saved"], 4),
                "cached_prompts": len(self.fallback_data),
                "avg_similarity": round(avg_similarity, 4),
            }

    def record_cache_hit(self, tokens_saved: int, cost_saved: float, similarity_score: float = 1.0):
        """Record a cache hit in metrics."""
        if self.use_redis:
            pipe = self.redis.pipeline()
            pipe.incr(self._prefix("metrics", "total_requests"))
            pipe.incr(self._prefix("metrics", "cache_hits"))
            pipe.incrby(self._prefix("metrics", "tokens_saved"), tokens_saved)
            pipe.incrbyfloat(self._prefix("metrics", "cost_saved"), cost_saved)
            pipe.incrbyfloat(self._prefix("metrics", "similarity_sum"), similarity_score)
            pipe.incr(self._prefix("metrics", "similarity_count"))
            pipe.execute()
        else:
            self.fallback_metrics["total_requests"] += 1
            self.fallback_metrics["cache_hits"] += 1
            self.fallback_metrics["tokens_saved"] += tokens_saved
            self.fallback_metrics["cost_saved"] += cost_saved
            self.fallback_metrics["similarity_sum"] += similarity_score
            self.fallback_metrics["similarity_count"] += 1

    def record_cache_miss(self, tokens_used: int):
        """Record a cache miss in metrics."""
        if self.use_redis:
            pipe = self.redis.pipeline()
            pipe.incr(self._prefix("metrics", "total_requests"))
            pipe.incr(self._prefix("metrics", "cache_misses"))
            pipe.execute()
        else:
            self.fallback_metrics["total_requests"] += 1
            self.fallback_metrics["cache_misses"] += 1

    def clear_all(self):
        """Clear all cache using SCAN (never KEYS or FLUSHDB)."""
        if self.use_redis:
            # Delete only keys matching our namespace prefix using SCAN
            deleted_count = 0
            for key in self.redis.scan_iter(match=f"{self.namespace}:{self.cache_version}:*", count=100):
                self.redis.delete(key)
                deleted_count += 1
            logger.warning(f"Cleared {deleted_count} cache keys (namespace: {self.namespace}:{self.cache_version})")
        else:
            self.fallback_data.clear()
            self.fallback_embeddings.clear()
            self.fallback_settings_index.clear()
            self.fallback_metrics = {
                "total_requests": 0,
                "cache_hits": 0,
                "cache_misses": 0,
                "tokens_saved": 0,
                "cost_saved": 0.0,
                "similarity_sum": 0.0,
                "similarity_count": 0,
            }
            self.fallback_recent_activity = []
            self.fallback_chart_history = {
                "timestamps": [],
                "hits": [],
                "misses": [],
            }
            logger.warning("All fallback cache cleared")