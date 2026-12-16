"""Login brute-force protection using the cache (per username and per IP)."""

import hashlib
import logging

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger("orgflow.security")


def _client_ip(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def _keys(request, username):
    user_key = hashlib.sha256((username or "").strip().lower().encode()).hexdigest()[:32]
    return [f"login-fail:user:{user_key}", f"login-fail:ip:{_client_ip(request)}"]


def is_locked(request, username):
    limit = settings.LOGIN_MAX_FAILURES
    user_key, ip_key = _keys(request, username)
    return cache.get(user_key, 0) >= limit or cache.get(ip_key, 0) >= limit * 4


def register_failure(request, username):
    for key in _keys(request, username):
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, settings.LOGIN_LOCKOUT_SECONDS)
    logger.info("Failed login for username=%r from ip=%s", (username or "")[:150], _client_ip(request))


def reset(request, username):
    cache.delete(_keys(request, username)[0])
