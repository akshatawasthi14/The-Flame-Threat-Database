from datetime import datetime, timedelta, timezone
import secrets
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import token_settings

hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_urlsafe(32))
ISSUER = "flame-threat-database"

def hash_password(password: str) -> str:
    return hasher.hash(password)

def verify_password(password: str, encoded: str | None) -> bool:
    try:
        valid = hasher.verify(encoded or dummy_hash, password)
    except (VerificationError, InvalidHashError):
        return False
    return encoded is not None and valid

def issue_token(user_id: int) -> tuple[str, str, datetime]:
    secret, ttl = token_settings()
    now = datetime.now(timezone.utc)
    session_id = uuid4().hex
    expires_at = now + timedelta(minutes=ttl)
    token = jwt.encode(
        {"sub": str(user_id), "jti": session_id, "iss": ISSUER, "iat": now, "exp": expires_at},
        secret,
        algorithm="HS256",
    )
    return token, session_id, expires_at

def token_identity(token: str) -> tuple[int, str]:
    secret, _ = token_settings()
    claims = jwt.decode(token, secret, algorithms=["HS256"], issuer=ISSUER,
                        options={"require": ["sub", "jti", "iss", "exp", "iat"]})
    user_id = int(claims["sub"])
    session_id = claims["jti"]
    if not 0 < user_id <= 2147483647 or len(session_id) != 32:
        raise ValueError("Invalid token identity.")
    return user_id, session_id
