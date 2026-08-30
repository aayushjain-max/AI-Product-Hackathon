import os
import time
import json
import hashlib
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger("nexus.ai_cache")

PROMPT_VERSION = "v2.1"
DEFAULT_CACHE_TTL_SECONDS = int(os.getenv("ANALYSIS_CACHE_TTL_SECONDS", "86400"))  # 24 hours


class AnalysisCache:
    """
    Thread-safe, content-hash based caching layer for AI analysis responses.
    Prevents repeated expensive LLM calls for identical content and prompts.
    """

    def __init__(self, max_entries: int = 1000, ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS):
        self._memory_cache: Dict[str, Dict[str, Any]] = {}
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._redis_client = None
        self._init_redis()

    def _init_redis(self):
        redis_url = os.getenv("REDIS_URL")
        if redis_url:
            try:
                import redis
                self._redis_client = redis.from_url(redis_url, decode_responses=True)
                logger.info("Connected to Redis cache for AI analysis responses.")
            except Exception as e:
                logger.warning("Redis cache connection failed (%s), falling back to in-memory cache.", e)
                self._redis_client = None

    def compute_cache_key(
        self,
        content: str,
        analysis_type: str = "conversation",
        model_name: str = "default",
        prompt_version: str = PROMPT_VERSION
    ) -> str:
        """
        Computes SHA-256 hash from normalized content + analysis_type + model_name + prompt_version.
        """
        norm_content = " ".join((content or "").strip().split())
        raw_key = f"{norm_content}|{analysis_type.lower()}|{model_name.lower()}|{prompt_version}"
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    def get(
        self,
        content: str,
        analysis_type: str = "conversation",
        model_name: str = "default",
        prompt_version: str = PROMPT_VERSION
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieves cached analysis result if present and unexpired.
        Returns None on cache miss or cache read error.
        """
        try:
            key = self.compute_cache_key(content, analysis_type, model_name, prompt_version)

            # 1. Try Redis if available
            if self._redis_client:
                try:
                    val = self._redis_client.get(f"ai_cache:{key}")
                    if val:
                        logger.info("[CACHE_HIT] Retrieved analysis from Redis cache (key: %s...)", key[:10])
                        return json.loads(val)
                except Exception as r_err:
                    logger.warning("Redis get error: %s", r_err)

            # 2. In-memory cache fallback
            entry = self._memory_cache.get(key)
            if entry:
                if time.time() < entry["expires_at"]:
                    logger.info("[CACHE_HIT] Retrieved analysis from in-memory cache (key: %s...)", key[:10])
                    return entry["data"]
                else:
                    # Expired entry
                    self._memory_cache.pop(key, None)

            return None
        except Exception as e:
            logger.warning("Cache lookup error: %s", e)
            return None

    def set(
        self,
        content: str,
        analysis_type: str,
        model_name: str,
        data: Dict[str, Any],
        prompt_version: str = PROMPT_VERSION,
        ttl_seconds: Optional[int] = None
    ) -> bool:
        """
        Stores validated, successful analysis result in cache.
        Does NOT cache failed analyses, fallback results, or empty payloads.
        """
        try:
            if not data or not isinstance(data, dict):
                return False

            # Check if this represents a failed or fallback analysis that should not be cached
            if data.get("fallback_reason") or data.get("analysis_mode") == "heuristic_error":
                return False

            ttl = ttl_seconds or self._ttl_seconds
            key = self.compute_cache_key(content, analysis_type, model_name, prompt_version)
            serialized = json.dumps(data)

            # 1. Store in Redis
            if self._redis_client:
                try:
                    self._redis_client.setex(f"ai_cache:{key}", ttl, serialized)
                except Exception as r_err:
                    logger.warning("Redis set error: %s", r_err)

            # 2. Store in In-memory cache
            if len(self._memory_cache) >= self._max_entries:
                # Evict oldest 10%
                keys_to_evict = list(self._memory_cache.keys())[: max(1, self._max_entries // 10)]
                for k in keys_to_evict:
                    self._memory_cache.pop(k, None)

            self._memory_cache[key] = {
                "data": data,
                "expires_at": time.time() + ttl
            }
            logger.info("[CACHE_STORED] Analysis cached successfully (key: %s..., TTL: %ds)", key[:10], ttl)
            return True
        except Exception as e:
            logger.warning("Cache write error: %s", e)
            return False

    def clear(self):
        """Clears all in-memory and Redis cached entries."""
        self._memory_cache.clear()
        if self._redis_client:
            try:
                keys = self._redis_client.keys("ai_cache:*")
                if keys:
                    self._redis_client.delete(*keys)
            except Exception as e:
                logger.warning("Redis clear error: %s", e)


analysis_cache = AnalysisCache()
