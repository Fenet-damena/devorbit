"""Limits on login and registration attempts."""

from django.conf import settings

from core.limits import clear_attempts, count_attempt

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


def count_login(request, email: str) -> None:
    # Counted before the password check, so parallel guesses can't slip through.
    count_attempt("login-address", client_address(request), LOGIN_PER_ADDRESS, LOGIN_WINDOW)
    count_attempt("login-account", email, LOGIN_PER_ACCOUNT, LOGIN_WINDOW)


def clear_login(email: str) -> None:
    clear_attempts("login-account", email)


def count_registration(request) -> None:
    count_attempt("register", client_address(request), REGISTER_PER_ADDRESS, REGISTER_WINDOW)
