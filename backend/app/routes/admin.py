from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.auth.permissions import DatabaseSession, require_role
from app.auth.security import hash_password
from app.enums import Role
from app.models.user import User
from app.schemas.auth import Credentials, UserResponse

router = APIRouter(prefix="/admin", tags=["Admin"])
Administrator = Annotated[User, Depends(require_role(Role.ADMIN))]


class StaffCreate(Credentials):
    role: Literal["investigator", "analyst", "leader"]


@router.get("/users", response_model=list[UserResponse])
def users(admin: Administrator, session: DatabaseSession,
          q: Annotated[str | None, Query(max_length=64)] = None,
          offset: Annotated[int, Query(ge=0)] = 0):
    query = select(User)
    if q and (value := q.strip().lower()):
        query = query.where(func.lower(User.username).contains(value, autoescape=True))
    return session.scalars(query.order_by(User.id.desc()).offset(offset).limit(25)).all()


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(data: StaffCreate, admin: Administrator, session: DatabaseSession):
    user = User(username=data.username.lower(), password_hash=hash_password(data.password), role=data.role)
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "Username unavailable.") from exc
    session.refresh(user)
    return user
