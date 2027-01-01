"""Count attempts, and refuse when there are too many. Shared by all server processes."""

import hashlib

from django.core.cache import cache
from rest_framework.exceptions import Throttled


def _key(kind: str, value: str) -> str:
    return f"limit:{kind}:{hashlib.sha256(value.encode()).hexdigest()}"


def count_attempt(kind: str, value: str, limit: int, window: int) -> None:
    key = _key(kind, value)
    cache.add(key, 0, window)
    try:
        attempts = cache.incr(key)
    except ValueError:  # The window ended between the two calls.
        cache.set(key, 1, window)
        attempts = 1
    if attempts > limit:
        raise Throttled(detail="Too many attempts. Please wait and try again.")


def clear_attempts(kind: str, value: str) -> None:
    cache.delete(_key(kind, value))
