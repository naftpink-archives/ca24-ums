from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import Throttled


def _keys(request, username):
    ip = request.META.get('REMOTE_ADDR', 'unknown')
    return (f'login-fail:user:{username.lower()}', f'login-fail:ip:{ip}')


def check_login_allowed(request, username):
    """Refuse a login attempt while the account or the address is locked out.

    Only failed attempts count, so a legitimate user who signs in correctly is
    never slowed down. Counters live in Django's cache (per process with the
    default local-memory cache; point CACHES at Redis or similar when running
    several workers).
    """
    user_key, ip_key = _keys(request, username)
    for key, limit in (
        (user_key, settings.LOGIN_MAX_FAILURES),
        (ip_key, settings.LOGIN_MAX_FAILURES_PER_IP),
    ):
        if cache.get(key, 0) >= limit:
            raise Throttled(wait=settings.LOGIN_LOCKOUT_SECONDS)


def record_login_failure(request, username):
    for key in _keys(request, username):
        # add() sets the window on the first failure; incr keeps counting
        # inside it, so the lockout ends a fixed time after the first miss.
        cache.add(key, 0, settings.LOGIN_LOCKOUT_SECONDS)
        cache.incr(key)


def clear_login_failures(request, username):
    cache.delete(_keys(request, username)[0])
