from .settings import *  # noqa: F403


DEBUG = False
PAYMENTS_ENABLED = False
PAYMENT_PROVIDER_MODE = "live"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
AUTH_THROTTLE_ENABLED = False
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "auth_limits": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "test-auth-limits"},
}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
MIDDLEWARE = [
    middleware
    for middleware in MIDDLEWARE  # noqa: F405
    if middleware != "whitenoise.middleware.WhiteNoiseMiddleware"
]

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.InMemoryStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
