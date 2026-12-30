"""Limits on login and registration attempts."""

import hashlib

from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import Throttled

LOGIN_WINDOW = 15 * 60
LOGIN_PER_ACCOUNT = 10
LOGIN_PER_ADDRESS = 50
REGISTER_WINDOW = 60 * 60
REGISTER_PER_ADDRESS = 20


def client_address(request) -> str:
    """The visitor's address. Only entries added by our own proxies are trusted."""
    forwarded = [
        part.strip() for part in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if part
    ]
    count = settings.TRUSTED_PROXY_COUNT
    if count and forwarded:
        return forwarded[-min(count, len(forwarded))]
    return request.META.get("REMOTE_ADDR", "")


def _key(kind: str, value: str) -> str:
    return f"limit:{kind}:{hashlib.sha256(value.encode()).hexdigest()}"


def _count_attempt(kind: str, value: str, limit: int, window: int) -> None:
    key = _key(kind, value)
    cache.add(key, 0, window)
    try:
        attempts = cache.incr(key)
    except ValueError:  # The window ended between the two calls.
        cache.set(key, 1, window)
        attempts = 1
    if attempts > limit:
        raise Throttled(detail="Too many attempts. Please wait and try again.")


def count_login(request, email: str) -> None:
    # Counted before the password check, so parallel guesses can't slip through.
    _count_attempt("login-address", client_address(request), LOGIN_PER_ADDRESS, LOGIN_WINDOW)
    _count_attempt("login-account", email, LOGIN_PER_ACCOUNT, LOGIN_WINDOW)


def clear_login(email: str) -> None:
    cache.delete(_key("login-account", email))


def count_registration(request) -> None:
    _count_attempt("register", client_address(request), REGISTER_PER_ADDRESS, REGISTER_WINDOW)
