from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import token_identity
from app.database import get_session
from app.enums import Role
from app.models.user import User
from app.models.session import AccessSession

DatabaseSession = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)

def sign_in_required():
    return HTTPException(401, "Sign in with a valid token.", headers={"WWW-Authenticate": "Bearer"})

def session_identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    if credentials is None:
        raise sign_in_required()
    try:
        return token_identity(credentials.credentials)
    except (InvalidTokenError, TypeError, ValueError) as exc:
        raise sign_in_required() from exc


SessionIdentity = Annotated[tuple[int, str], Depends(session_identity)]


def current_user(identity: SessionIdentity, session: DatabaseSession) -> User:
    user_id, session_id = identity
    user = session.scalar(
        select(User).join(AccessSession, AccessSession.user_id == User.id).where(
            User.id == user_id, AccessSession.id == session_id,
            AccessSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if user is None:
        raise sign_in_required()
    return user

def require_role(*roles: Role):
    def check(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(403, "This role cannot use the requested endpoint.")
        return user
    return check
