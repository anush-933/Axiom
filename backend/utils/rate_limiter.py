# Token bucket rate limiter for Groq API
import asyncio
import time
from collections import defaultdict


class TokenBucketRateLimiter:
    """Per-model token bucket to stay within Groq daily limits."""

    DAILY_LIMITS = {
        "llama-3.3-70b-versatile": 6000,   # requests/day
        "llama-3.1-8b-instant": 14400,      # requests/day
    }

    def __init__(self):
        self._counts = defaultdict(int)
        self._reset_date = {}
        self._lock = asyncio.Lock()

    async def check_and_increment(self, model: str) -> bool:
        async with self._lock:
            today = time.strftime("%Y-%m-%d")
            key = f"{model}:{today}"
            if self._reset_date.get(model) != today:
                self._counts[key] = 0
                self._reset_date[model] = today
            limit = self.DAILY_LIMITS.get(model, 6000)
            if self._counts[key] >= limit:
                return False
            self._counts[key] += 1
            return True

    async def get_usage(self, model: str) -> dict:
        today = time.strftime("%Y-%m-%d")
        key = f"{model}:{today}"
        limit = self.DAILY_LIMITS.get(model, 6000)
        return {
            "model": model,
            "used": self._counts[key],
            "limit": limit,
            "remaining": limit - self._counts[key],
        }


rate_limiter = TokenBucketRateLimiter()
