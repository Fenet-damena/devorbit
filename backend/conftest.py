import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def memory_cache(settings):
    """Keep tests away from the real Redis, and start each one with no recorded attempts."""
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    cache.clear()
