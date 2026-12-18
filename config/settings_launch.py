"""Strict settings for the first public Bahasha web release."""

from ipaddress import ip_network
from urllib.parse import urlsplit

from .settings import *  # noqa: F403


def validate_launch_settings():
    """Refuse to start without the public release's required controls."""
    problems = []
    if DEBUG or PAYMENTS_ENABLED or PAYMENT_PROVIDER_MODE != "live":
        problems.append("Disable DEBUG and payments, and set PAYMENT_PROVIDER_MODE=live.")
    if len(SECRET_KEY) < 50 or SECRET_KEY.startswith(("django-insecure-", "change-me")):
        problems.append("Set DJANGO_SECRET_KEY to a unique random secret of at least 50 characters.")
    if (not ALLOWED_HOSTS or any(host == "*" or host.startswith(".") for host in ALLOWED_HOSTS)
            or not any(host not in {"localhost", "127.0.0.1", "[::1]", "your-domain.com"} for host in ALLOWED_HOSTS)):
        problems.append("Set DJANGO_ALLOWED_HOSTS to explicit public hostnames (plus localhost for health checks).")
    if not all((SECURE_SSL_REDIRECT, SESSION_COOKIE_SECURE, CSRF_COOKIE_SECURE, SECURE_HSTS_SECONDS > 0)):
        problems.append("Enable HTTPS redirect, secure cookies, and HSTS.")
    if not SECURE_PROXY_SSL_HEADER or not AUTH_TRUSTED_PROXY_NETWORKS:
        problems.append("Configure the controlled HTTPS proxy and explicit trusted peer networks.")
    try:
        if any(ip_network(value).prefixlen == 0 for value in AUTH_TRUSTED_PROXY_NETWORKS):
            problems.append("A trusted proxy network cannot include the whole internet.")
    except ValueError:
        problems.append("BAHASHA_AUTH_TRUSTED_PROXY_NETWORKS must contain valid CIDRs.")
    redis_url = urlsplit(AUTH_REDIS_URL)
    if not AUTH_THROTTLE_ENABLED or redis_url.scheme not in {"redis", "rediss"} or not redis_url.hostname:
        problems.append("Enable authentication rate limits and configure a shared Redis URL.")
    if (EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend" or EMAIL_HOST in {"localhost", "smtp.example.com"}
            or not EMAIL_HOST_USER or not EMAIL_HOST_PASSWORD or EMAIL_HOST_PASSWORD == "change-me"
            or not (EMAIL_USE_TLS != EMAIL_USE_SSL) or "@localhost" in DEFAULT_FROM_EMAIL):
        problems.append("Configure a real, authenticated SMTP relay with TLS and a verified sender.")
    if DATABASES["default"]["PASSWORD"] in {"change-me", "password", "postgres"}:
        problems.append("Replace the example PostgreSQL password.")
    if problems:
        raise ImproperlyConfigured("Public launch configuration: " + " ".join(problems))


validate_launch_settings()
