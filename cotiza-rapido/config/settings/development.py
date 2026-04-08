"""
config/settings/development.py
Overrides específicos para entorno local.
"""
from .base import *
from decouple import config

DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("DB_NAME", default="cotizarapido_dev"),
        "USER": config("DB_USER", default="postgres"),
        "PASSWORD": config("DB_PASSWORD", default="postgres"),
        "HOST": config("DB_HOST", default="localhost"),
        "PORT": config("DB_PORT", default="5432"),
    }
}

# En desarrollo, permitimos el frontend de React en Vite (puerto 5173)
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

# Muestra emails en consola en lugar de enviarlos
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Logging básico de queries SQL en desarrollo (muy útil para detectar N+1 temprano)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "loggers": {
        "django.db.backends": {
            "handlers": ["console"],
            "level": "DEBUG",  # Cambiá a WARNING para silenciar los queries
        },
    },
}
