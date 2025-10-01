"""Production settings for deployment."""

from .base import *

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = int(os.environ.get("DEBUG", default=0))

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
SECURE_SSL_REDIRECT = int(os.environ.get("SECURE_SSL_REDIRECT", default=0))
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", default=31536000))
# SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
# SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Session security
SESSION_COOKIE_SECURE = int(os.environ.get("SESSION_COOKIE_SECURE", default=1))
CSRF_COOKIE_SECURE = int(os.environ.get("CSRF_COOKIE_SECURE", default=1))

# Production email backend settings
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND")
EMAIL_HOST = os.environ.get("EMAIL_HOST")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT"))
EMAIL_USE_TLS = bool(int(os.environ.get("EMAIL_USE_TLS")))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD")
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT"))
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL")

# Production cache configuration
# CACHES = {
#     'default': {
#         'BACKEND': 'django_prometheus.cache.backends.redis.RedisCache',
#         'LOCATION': os.environ.get('REDIS_URL', 'redis://redis:6379/1'),
#     }
# }
