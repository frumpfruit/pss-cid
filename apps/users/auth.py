from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from ninja.errors import HttpError
from ninja.security import HttpBearer

User = get_user_model()


def create_access_token(user) -> str:
    """Generate a signed JWT access token for the given user."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "user_id": user.id,
        "username": user.username,
        "role": user.role,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


class AuthBearer(HttpBearer):
    """Django Ninja Bearer token authentication using JWT."""

    def authenticate(self, request, token: str):
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
            )
        except jwt.InvalidTokenError as exc:
            raise HttpError(401, "Token tidak valid atau kedaluwarsa.") from exc

        user_id = payload.get("user_id")
        if not user_id:
            raise HttpError(401, "Token tidak valid.")

        user = User.objects.filter(id=user_id, is_active=True).first()
        if not user:
            raise HttpError(401, "Pengguna tidak ditemukan atau tidak aktif.")
        return user


def require_admin(request) -> None:
    """Ensure the authenticated user has the admin role."""
    user = getattr(request, "auth", None)
    if not user or user.role != User.Role.ADMIN:
        raise HttpError(403, "Akses ditolak. Hanya admin yang diizinkan.")
