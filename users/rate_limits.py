import ipaddress
import logging
import time

from django.conf import settings
from django.core.cache import caches
from django.http import JsonResponse
from django.utils.crypto import salted_hmac
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

# Fixed windows, shared across workers when the Redis backend is configured.
POLICIES = {
    "login": (60, 30, 8),
    # Phones renew every 15 minutes, and many can share one mobile network address.
    "token_refresh": (60, 300, 10),
    # A congregation may register together from one shared connection.
    "registration": (600, 60, None),
    "recovery": (900, 15, 4),
    "recovery_confirm": (600, 30, None),
    "setup_confirm": (600, 30, None),
    "password_change": (900, 30, 10),
    "staff_mail": (900, 30, 4),
    "application_issue": (900, 30, 4),
    "application_email": (900, 12, 3),
    "application_verify": (900, 30, 10),
}


def parse_address(value):
    """Parse exactly one IP, normalizing mapped IPv4 addresses."""
    try:
        address = ipaddress.ip_address(value)
    except (TypeError, ValueError):
        return None
    return getattr(address, "ipv4_mapped", None) or address


def request_address(request):
    """Trust a replacement client IP only from explicitly trusted proxy peers."""
    peer = parse_address(request.META.get("REMOTE_ADDR"))
    if peer is None:
        return "unknown"
    if any(peer in ipaddress.ip_network(network, strict=True) for network in settings.AUTH_TRUSTED_PROXY_NETWORKS):
        forwarded = parse_address(request.META.get("HTTP_X_REAL_IP"))
        if forwarded is not None:
            peer = forwarded
    # Group IPv6 privacy addresses by subnet so ordinary address rotation
    # does not create a new per-client budget for each address.
    return str(ipaddress.ip_network((peer, 64), strict=False)) if peer.version == 6 else str(peer)


def count_attempt(cache, policy, scope, value, bucket, seconds):
    """Atomically count requests without retaining raw account identifiers."""
    digest = salted_hmac("bahasha-auth-limits", f"{policy}:{scope}:{value}").hexdigest()
    key = f"auth:v1:{digest}:{bucket}"
    if cache.add(key, 1, timeout=seconds + 1):
        return 1
    return cache.incr(key)


def throttle_response(request, policy, identifier=""):
    """Return a retryable response when a client or account reaches its limit."""
    if not settings.AUTH_THROTTLE_ENABLED:
        return None
    seconds, ip_limit, account_limit = POLICIES[policy]
    now = int(time.time())
    bucket, offset = divmod(now, seconds)
    cache = caches["auth_limits"]
    try:
        blocked = count_attempt(cache, policy, "ip", request_address(request), bucket, seconds) > ip_limit
        if not blocked and identifier and account_limit:
            blocked = count_attempt(
                cache, policy, "account", identifier.strip().casefold(), bucket, seconds,
            ) > account_limit
    except (RedisError, OSError, ValueError):
        logger.error("Authentication rate limiter unavailable (%s).", policy)
        return JsonResponse(
            {"error": "This service is temporarily unavailable. Try again shortly.",
             "detail": "This service is temporarily unavailable. Try again shortly."},
            status=503, headers={"Retry-After": "30", "Cache-Control": "no-store"},
        )
    if blocked:
        message = "Too many attempts. Please wait before trying again."
        return JsonResponse({"error": message, "detail": message}, status=429,
                            headers={"Retry-After": str(seconds - offset), "Cache-Control": "no-store"})
    return None
