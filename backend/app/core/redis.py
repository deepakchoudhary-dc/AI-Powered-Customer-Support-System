"""
Redis configuration and connection management.
Handles caching and session storage.
"""

import redis.asyncio as redis
import json
from typing import Optional, Any, Union
import structlog
from datetime import timedelta

from app.core.config import settings

logger = structlog.get_logger()

# Global Redis connection
redis_client: Optional[redis.Redis] = None


class RedisManager:
    """Redis connection and operations manager."""
    
    def __init__(self):
        self.client: Optional[redis.Redis] = None
    
    async def connect(self):
        """Establish Redis connection."""
        try:
            self.client = redis.from_url(
                settings.REDIS_URL,
                password=settings.REDIS_PASSWORD,
                db=settings.REDIS_DB,
                encoding="utf-8",
                decode_responses=True
            )
            
            # Test connection
            await self.client.ping()
            logger.info("Redis connection established successfully")
            
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    async def disconnect(self):
        """Close Redis connection."""
        if self.client:
            await self.client.close()
            logger.info("Redis connection closed")
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        expire: Optional[Union[int, timedelta]] = None
    ) -> bool:
        """Set a value in Redis with optional expiration."""
        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            
            result = await self.client.set(key, value, ex=expire)
            return result
        except Exception as e:
            logger.error(f"Failed to set Redis key {key}: {e}")
            return False
    
    async def get(self, key: str) -> Optional[Any]:
        """Get a value from Redis."""
        try:
            value = await self.client.get(key)
            if value is None:
                return None
            
            # Try to parse as JSON
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return value
                
        except Exception as e:
            logger.error(f"Failed to get Redis key {key}: {e}")
            return None
    
    async def delete(self, key: str) -> bool:
        """Delete a key from Redis."""
        try:
            result = await self.client.delete(key)
            return bool(result)
        except Exception as e:
            logger.error(f"Failed to delete Redis key {key}: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if a key exists in Redis."""
        try:
            result = await self.client.exists(key)
            return bool(result)
        except Exception as e:
            logger.error(f"Failed to check Redis key {key}: {e}")
            return False
    
    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """Increment a numeric value in Redis."""
        try:
            result = await self.client.incrby(key, amount)
            return result
        except Exception as e:
            logger.error(f"Failed to increment Redis key {key}: {e}")
            return None
    
    async def set_hash(self, key: str, mapping: dict, expire: Optional[int] = None) -> bool:
        """Set a hash in Redis."""
        try:
            await self.client.hset(key, mapping=mapping)
            if expire:
                await self.client.expire(key, expire)
            return True
        except Exception as e:
            logger.error(f"Failed to set Redis hash {key}: {e}")
            return False
    
    async def get_hash(self, key: str) -> Optional[dict]:
        """Get a hash from Redis."""
        try:
            result = await self.client.hgetall(key)
            return result if result else None
        except Exception as e:
            logger.error(f"Failed to get Redis hash {key}: {e}")
            return None
    
    async def get_hash_field(self, key: str, field: str) -> Optional[str]:
        """Get a specific field from a Redis hash."""
        try:
            result = await self.client.hget(key, field)
            return result
        except Exception as e:
            logger.error(f"Failed to get Redis hash field {key}.{field}: {e}")
            return None
    
    async def list_push(self, key: str, *values) -> Optional[int]:
        """Push values to a Redis list."""
        try:
            result = await self.client.lpush(key, *values)
            return result
        except Exception as e:
            logger.error(f"Failed to push to Redis list {key}: {e}")
            return None
    
    async def list_pop(self, key: str) -> Optional[str]:
        """Pop a value from a Redis list."""
        try:
            result = await self.client.lpop(key)
            return result
        except Exception as e:
            logger.error(f"Failed to pop from Redis list {key}: {e}")
            return None
    
    async def list_range(self, key: str, start: int = 0, end: int = -1) -> list:
        """Get a range of values from a Redis list."""
        try:
            result = await self.client.lrange(key, start, end)
            return result if result else []
        except Exception as e:
            logger.error(f"Failed to get Redis list range {key}: {e}")
            return []


# Global Redis manager instance
redis_manager = RedisManager()


async def init_redis():
    """Initialize Redis connection."""
    global redis_client
    await redis_manager.connect()
    redis_client = redis_manager.client


async def close_redis():
    """Close Redis connection."""
    await redis_manager.disconnect()


def get_redis() -> RedisManager:
    """Get Redis manager instance for dependency injection."""
    return redis_manager


# Cache utilities
class CacheKeys:
    """Redis cache key templates."""
    
    USER_SESSION = "session:user:{user_id}"
    USER_PROFILE = "profile:user:{user_id}"
    TICKET_CACHE = "ticket:{ticket_id}"
    CONVERSATION_CACHE = "conversation:{conversation_id}"
    AI_RESPONSE_CACHE = "ai_response:{query_hash}"
    RATE_LIMIT = "rate_limit:{user_id}:{endpoint}"
    
    @staticmethod
    def user_session(user_id: int) -> str:
        return CacheKeys.USER_SESSION.format(user_id=user_id)
    
    @staticmethod
    def user_profile(user_id: int) -> str:
        return CacheKeys.USER_PROFILE.format(user_id=user_id)
    
    @staticmethod
    def ticket_cache(ticket_id: int) -> str:
        return CacheKeys.TICKET_CACHE.format(ticket_id=ticket_id)
    
    @staticmethod
    def conversation_cache(conversation_id: int) -> str:
        return CacheKeys.CONVERSATION_CACHE.format(conversation_id=conversation_id)
    
    @staticmethod
    def ai_response_cache(query_hash: str) -> str:
        return CacheKeys.AI_RESPONSE_CACHE.format(query_hash=query_hash)
    
    @staticmethod
    def rate_limit(user_id: int, endpoint: str) -> str:
        return CacheKeys.RATE_LIMIT.format(user_id=user_id, endpoint=endpoint)
