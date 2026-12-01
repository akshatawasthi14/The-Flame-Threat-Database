"""Authentication dependencies, role guards and the single clearance rule."""
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.database import get_db
from app.enums import Role
from app.models import User
from app.utils.exceptions import Forbidden, NotFound, Unauthorized

_bearer = HTTPBearer(auto_error=False)
MAX_ID = 2**31 - 1


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
                 db: Session = Depends(get_db)) -> User:
    if credentials is None:
        raise Unauthorized("Missing bearer token")
    # role and clearance are re-read from the database, so a demotion or a disabled
    # account takes effect on the next request, not when the token expires
    user = db.get(User, decode_access_token(credentials.credentials))
    if user is None or not user.is_active:
        raise Unauthorized("Account is not available")
    return user


def require_role(*roles: Role):
    def guard(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise Forbidden("Your role does not allow this action")
        return user

    return guard


require_reviewer = require_role(Role.ANALYST, Role.ADMIN)
require_admin = require_role(Role.ADMIN)


def clearance_filter(model, user: User):
    """THE clearance rule: used by every list, search, retrieval and statistics query."""
    return model.clearance <= user.clearance


def get_visible(db: Session, model, item_id: int, user: User, label: str):
    """Fetch by id with the rule applied. Hidden and missing look identical (404)."""
    item = None
    if 0 < item_id <= MAX_ID:
        item = db.scalar(select(model).where(model.id == item_id, clearance_filter(model, user)))
    if item is None:
        raise NotFound(f"{label} {item_id} not found")
    return item


def ensure_can_assign(user: User, clearance: int) -> None:
    if clearance > user.clearance:
        raise Forbidden("You cannot set a clearance above your own")
