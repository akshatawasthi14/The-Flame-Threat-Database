"""Audit rows join the caller's transaction: the change and its trail commit together."""
from sqlalchemy.orm import Session

from app.models import AuditLog


def record(db: Session, user_id: int | None, action: str, entity_type: str,
           entity_id: int | None = None) -> None:
    db.add(AuditLog(user_id=user_id, action=str(action), entity_type=entity_type, entity_id=entity_id))
