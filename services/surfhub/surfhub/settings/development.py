"""Development settings for local debugging and development."""

from .base import *

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

# Dev-only fallback so the app boots without SECRET_KEY in the environment.
# Production refuses to start without a real key (see production.py).
SECRET_KEY = SECRET_KEY or "dev-insecure-key-not-for-prod"  # noqa: F405

SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0

# Development allowed hosts
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver", "0.0.0.0"]

# Add development-only apps (none currently needed)
# INSTALLED_APPS += []

# Add development-only middleware (none currently needed)
# MIDDLEWARE += []

# Extended internal IPs for development tools
INTERNAL_IPS += [
    "0.0.0.0",
    "172.17.0.1",  # Common Docker bridge IP
    "172.18.0.1",  # Docker Compose network IP
]

# Development logging - more verbose
LOGGING["root"]["level"] = "DEBUG"
LOGGING["loggers"]["django"]["level"] = "DEBUG"

# Add more detailed loggers for development
LOGGING["loggers"].update(
    {
        "surf": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "weather": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "users": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "celery": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    }
)

# Development database settings (can be overridden by environment variables)
# Uses same PostgreSQL setup as production but with more lenient settings

# CSRF settings for development
CSRF_TRUSTED_ORIGINS = []

# Development-specific settings
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
if os.environ.get("EMAIL_BACKEND") == "django.core.mail.backends.smtp.EmailBackend":
    EMAIL_HOST = os.environ.get("EMAIL_HOST")
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT"))
    EMAIL_USE_TLS = bool(int(os.environ.get("EMAIL_USE_TLS")))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD")
    EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT"))
    DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL")

# Celery debugging - can be overridden with environment variables for debugging
CELERY_TASK_ALWAYS_EAGER = bool(int(os.getenv("CELERY_TASK_ALWAYS_EAGER", "0")))
CELERY_TASK_EAGER_PROPAGATES = bool(int(os.getenv("CELERY_TASK_EAGER_PROPAGATES", "0")))

# Cache configuration for development (optional - can use dummy cache for faster development)
# CACHES = {
#     'default': {
#         'BACKEND': 'django.core.cache.backends.dummy.DummyCache',
#     }
# }
