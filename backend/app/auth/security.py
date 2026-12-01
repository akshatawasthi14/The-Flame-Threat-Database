"""Argon2id password hashing and HS256 tokens."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import jwt

from app.config import get_settings
from app.utils.exceptions import Unauthorized

ALGORITHM = "HS256"


@lru_cache
def _hasher():
    from pwdlib import PasswordHash

    return PasswordHash.recommended()            # Argon2id


def hash_password(password: str) -> str:
    return _hasher().hash(password)


@lru_cache
def dummy_hash() -> str:
    """Verified when the email is unknown, so both failures take the same time."""
    return hash_password("dummy-password-for-timing")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher().verify(password, password_hash)
    except Exception:
        return False                              # a corrupt hash fails closed


def create_access_token(user_id: int, role: str, clearance: int, now: datetime | None = None) -> str:
    settings = get_settings()
    now = now or datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "role": str(role), "clearance": clearance,
              "iat": now, "exp": now + timedelta(minutes=settings.jwt_expire_minutes)}
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    """Returns the user id. The fixed algorithm list blocks 'alg=none' tokens."""
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM],
                            options={"require": ["sub", "exp"]})
        return int(claims["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise Unauthorized("Invalid or expired token") from exc
