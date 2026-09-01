"""Production settings for deployment."""

from django.core.exceptions import ImproperlyConfigured

from .base import *
from .base import _envbool  # underscore-prefixed names are excluded by ``import *``

# Fail loud rather than booting with an insecure inherited default.
if not (SECRET_KEY or "").strip():  # noqa: F405
    raise ImproperlyConfigured(
        "SECRET_KEY environment variable is required in production"
    )

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = _envbool("DEBUG", False)  # noqa: F405

# Production allowed hosts from environment
ALLOWED_HOSTS = os.environ.get(
    "DJANGO_ALLOWED_HOSTS", default="localhost 127.0.0.1"
).split(" ")

# CSRF trusted origins for production
CSRF_TRUSTED_ORIGINS = (
    os.environ.get("CSRF_TRUSTED_ORIGINS", default="").split(" ")
    if os.environ.get("CSRF_TRUSTED_ORIGINS")
    else []
)

# Production logging - optimized for monitoring
LOGGING["root"]["level"] = "WARNING"
LOGGING["loggers"]["django"]["level"] = "INFO"

# Add production-specific loggers
LOGGING["loggers"].update(
    {
        "surf": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "weather": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "users": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "celery": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    }
)

# Security settings for production
SECURE_SSL_REDIRECT = _envbool("SECURE_SSL_REDIRECT", True)  # noqa: F405
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = _envbool(  # noqa: F405
    "SECURE_CONTENT_TYPE_NOSNIFF", True
)
# nginx terminates TLS and forwards X-Forwarded-Proto (surfpulse.conf); clients
# cannot reach Django directly, so trusting this header is safe. Without it
# request.is_secure() is always False and the HSTS header is never emitted.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Session security
SESSION_COOKIE_SECURE = _envbool("SESSION_COOKIE_SECURE", True)  # noqa: F405
CSRF_COOKIE_SECURE = _envbool("CSRF_COOKIE_SECURE", True)  # noqa: F405

# Production email backend settings
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = _envbool("EMAIL_USE_TLS", True)  # noqa: F405
EMAIL_USE_SSL = _envbool("EMAIL_USE_SSL", False)  # noqa: F405
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", "60"))
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "mail@localhost")

# Production cache configuration
# CACHES = {
#     'default': {
#         'BACKEND': 'django_prometheus.cache.backends.redis.RedisCache',
#         'LOCATION': os.environ.get('REDIS_URL', 'redis://redis:6379/1'),
#     }
# }
