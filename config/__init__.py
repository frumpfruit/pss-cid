"""Config package initialization."""

try:
    from .celery import app as celery_app
except ImportError:  # Allows running local host tests without Celery installed
    celery_app = None

__all__ = ("celery_app",)
