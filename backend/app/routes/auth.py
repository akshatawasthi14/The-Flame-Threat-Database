from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.auth.permissions import DatabaseSession, SessionIdentity, current_user
from app.auth.rate_limit import Limit, charge, client_address
from app.auth.security import hash_password, issue_token, verify_password
from app.enums import Role
from app.models.user import User
from app.models.session import AccessSession
from app.schemas.auth import Credentials, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/me", response_model=UserResponse)
def me(user: Annotated[User, Depends(current_user)]):
    return user

@router.post("/register", response_model=UserResponse, status_code=201)
def register(data: Credentials, request: Request, session: DatabaseSession):
    charge(session, Limit("registration", client_address(request), 30, 600))
    user = User(username=data.username.lower(), password_hash=hash_password(data.password),
                role=Role.REPORTER.value)
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "Username unavailable.") from exc
    session.refresh(user)
    return user

@router.post("/login", response_model=TokenResponse)
def login(data: Credentials, request: Request, session: DatabaseSession):
    username = data.username.lower()
    charge(session, Limit("login-address", client_address(request), 120, 600),
           Limit("login-account", username, 12, 600))
    user = session.scalar(select(User).where(User.username == username))
    if not verify_password(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Invalid username or password.", headers={"WWW-Authenticate": "Bearer"})
    token, session_id, expiry = issue_token(user.id)
    session.add(AccessSession(id=session_id, user_id=user.id, expires_at=expiry))
    session.commit()
    return TokenResponse(access_token=token)


@router.post("/logout", status_code=204)
def logout(identity: SessionIdentity, session: DatabaseSession):
    user_id, session_id = identity
    session.execute(delete(AccessSession).where(AccessSession.id == session_id, AccessSession.user_id == user_id))
    session.commit()
    return Response(status_code=204)
