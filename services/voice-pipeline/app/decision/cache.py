"""Operational cache manager using Redis.

Manages TTL-based cache for operational answers (schedules, hours, providers).
Supports cache invalidation and warming.
"""

import hashlib
import json
import time
from typing import Any

import redis.asyncio as redis
import structlog
from prometheus_client import Counter, Gauge, Histogram

logger = structlog.get_logger()

# Metrics
cache_hits = Counter(
    "cache_hits_total",
    "Total cache hits",
    ["entry_type"],
)
cache_misses = Counter(
    "cache_misses_total",
    "Total cache misses",
    ["entry_type"],
)
cache_invalidations = Counter(
    "cache_invalidations_total",
    "Total cache invalidations",
)
cache_size = Gauge(
    "cache_size_bytes",
    "Estimated cache size in bytes",
)
cache_entries = Gauge(
    "cache_entries_total",
    "Total cache entries",
)
cache_latency = Histogram(
    "cache_latency_ms",
    "Cache operation latency",
    ["operation"],
)


class CacheManager:
    """Redis-backed operational cache for voice responses.

    Key structure: tenant:{tenant_id}:cache:{intent}:{hash}
    TTL management per entry type:
    - schedule: 5min
    - hours: 1hr
    - provider: 15min
    - directions: 1hr
    - billing: 5min

    Parameters
    ----------
    redis_url : str
        Redis connection URL
    """

    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.redis_url = redis_url
        self.client: redis.Redis | None = None

        # TTL per entry type (seconds)
        self.ttl_config = {
            "schedule": 300,  # 5 min
            "hours": 3600,  # 1 hr
            "provider": 900,  # 15 min
            "directions": 3600,  # 1 hr
            "billing": 300,  # 5 min
            "availability": 600,  # 10 min
            "general": 1800,  # 30 min
        }

    async def connect(self) -> None:
        """Establish Redis connection."""
        try:
            self.client = await redis.from_url(self.redis_url, decode_responses=True)
            await self.client.ping()
            logger.info("cache_redis_connected")
        except Exception as e:
            logger.error("cache_redis_connect_failed", error=str(e))
            raise

    async def disconnect(self) -> None:
        """Close Redis connection."""
        if self.client:
            await self.client.close()
            logger.info("cache_redis_disconnected")

    async def get(
        self,
        intent: str,
        language: str = "en",
        tenant_id: str | None = None,
        query_hash: str | None = None,
    ) -> str | None:
        """Get cached response.

        Parameters
        ----------
        intent : str
            Intent type
        language : str
            Language code
        tenant_id : str | None
            Tenant ID for scoping
        query_hash : str | None
            Optional hash to differentiate similar queries

        Returns
        -------
        str | None
            Cached response or None
        """
        if not self.client:
            return None

        start = time.time()

        # Build cache key
        tenant = tenant_id or "default"
        if query_hash:
            key = f"tenant:{tenant}:cache:{intent}:{language}:{query_hash}"
        else:
            key = f"tenant:{tenant}:cache:{intent}:{language}"

        try:
            value = await self.client.get(key)
            elapsed_ms = (time.time() - start) * 1000
            cache_latency.labels(operation="get").observe(elapsed_ms)

            if value:
                cache_hits.labels(entry_type=intent).inc()
                logger.debug("cache_hit", key=key, language=language)
                return value
            else:
                cache_misses.labels(entry_type=intent).inc()
                logger.debug("cache_miss", key=key, language=language)
                return None

        except Exception as e:
            logger.error("cache_get_failed", key=key, error=str(e))
            return None

    async def set(
        self,
        intent: str,
        response_text: str,
        language: str = "en",
        entry_type: str | None = None,
        tenant_id: str | None = None,
        query_hash: str | None = None,
    ) -> bool:
        """Set cached response.

        Parameters
        ----------
        intent : str
            Intent type
        response_text : str
            Response to cache
        language : str
            Language code
        entry_type : str | None
            Entry type (for TTL lookup)
        tenant_id : str | None
            Tenant ID
        query_hash : str | None
            Optional hash

        Returns
        -------
        bool
            Success
        """
        if not self.client:
            return False

        start = time.time()

        tenant = tenant_id or "default"
        if query_hash:
            key = f"tenant:{tenant}:cache:{intent}:{language}:{query_hash}"
        else:
            key = f"tenant:{tenant}:cache:{intent}:{language}"

        # Determine TTL
        entry_type = entry_type or intent
        ttl = self.ttl_config.get(entry_type, self.ttl_config["general"])

        try:
            await self.client.setex(key, ttl, response_text)
            elapsed_ms = (time.time() - start) * 1000
            cache_latency.labels(operation="set").observe(elapsed_ms)
            logger.debug("cache_set", key=key, ttl=ttl, language=language)
            return True

        except Exception as e:
            logger.error("cache_set_failed", key=key, error=str(e))
            return False

    async def invalidate(
        self,
        intent: str | None = None,
        tenant_id: str | None = None,
    ) -> int:
        """Invalidate cache entries.

        Parameters
        ----------
        intent : str | None
            Specific intent to invalidate (or all if None)
        tenant_id : str | None
            Tenant to scope

        Returns
        -------
        int
            Number of keys deleted
        """
        if not self.client:
            return 0

        start = time.time()
        tenant = tenant_id or "default"

        try:
            if intent:
                # Specific intent
                pattern = f"tenant:{tenant}:cache:{intent}:*"
            else:
                # All intents for tenant
                pattern = f"tenant:{tenant}:cache:*"

            keys = await self.client.keys(pattern)
            if keys:
                deleted = await self.client.delete(*keys)
                cache_invalidations.inc(deleted)
                elapsed_ms = (time.time() - start) * 1000
                cache_latency.labels(operation="invalidate").observe(elapsed_ms)
                logger.info(
                    "cache_invalidated",
                    pattern=pattern,
                    deleted=deleted,
                )
                return deleted
            return 0

        except Exception as e:
            logger.error("cache_invalidate_failed", pattern=pattern, error=str(e))
            return 0

    async def warm_cache(
        self,
        warming_data: dict,
        tenant_id: str | None = None,
    ) -> int:
        """Warm cache with pre-populated data.

        Parameters
        ----------
        warming_data : dict
            Data to pre-populate: {intent: {language: response}}
        tenant_id : str | None
            Tenant ID

        Returns
        -------
        int
            Number of entries set
        """
        if not self.client:
            return 0

        count = 0
        tenant = tenant_id or "default"

        try:
            for intent, lang_responses in warming_data.items():
                if isinstance(lang_responses, dict):
                    for language, response_text in lang_responses.items():
                        success = await self.set(
                            intent=intent,
                            response_text=response_text,
                            language=language,
                            entry_type=intent,
                            tenant_id=tenant,
                        )
                        if success:
                            count += 1
                else:
                    # Simple text response, use "en" default
                    success = await self.set(
                        intent=intent,
                        response_text=lang_responses,
                        language="en",
                        entry_type=intent,
                        tenant_id=tenant,
                    )
                    if success:
                        count += 1

            logger.info("cache_warmed", count=count, tenant=tenant)
            return count

        except Exception as e:
            logger.error("cache_warming_failed", error=str(e))
            return count

    async def get_stats(self) -> dict:
        """Get cache statistics."""
        if not self.client:
            return {}

        try:
            info = await self.client.info("memory")
            keys_count = await self.client.dbsize()

            return {
                "used_memory_human": info.get("used_memory_human", "N/A"),
                "used_memory_bytes": info.get("used_memory", 0),
                "keys_count": keys_count,
            }

        except Exception as e:
            logger.error("cache_stats_failed", error=str(e))
            return {}

    def hash_query(self, query: str) -> str:
        """Generate hash for query differentiation.

        Parameters
        ----------
        query : str
            Query string

        Returns
        -------
        str
            Hash digest
        """
        return hashlib.md5(query.encode()).hexdigest()[:8]
