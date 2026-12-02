from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import randbelow
from typing import NamedTuple

from fastapi import HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.session import AccessSession, RequestCounter


class Limit(NamedTuple):
    scope: str
    value: str
    maximum: int
    seconds: int


def client_address(request: Request) -> str:
    # Uvicorn only interprets forwarded addresses from explicitly trusted proxy peers.
    return request.client.host if request.client is not None else "unknown"


def charge(session: Session, *limits: Limit) -> None:
    now = datetime.now(timezone.utc)
    insert = postgres_insert if session.get_bind().dialect.name == "postgresql" else sqlite_insert
    retry_after = 0
    # The same order is used by concurrent requests that charge multiple buckets.
    for limit in sorted(limits):
        started = int(now.timestamp()) // limit.seconds * limit.seconds
        expiry = datetime.fromtimestamp(started, timezone.utc) + timedelta(seconds=limit.seconds)
        key = sha256(f"{limit.scope}:{limit.value}:{started}".encode()).hexdigest()
        statement = insert(RequestCounter).values(bucket=key, hits=1, expires_at=expiry)
        update = statement.on_conflict_do_update(
            index_elements=[RequestCounter.bucket], set_={"hits": RequestCounter.hits + 1},
        ).returning(RequestCounter.hits)
        hits = session.scalar(update)
        if hits > limit.maximum:
            retry_after = max(retry_after, 1 + int((expiry - now).total_seconds()))

    if randbelow(128) == 0:
        session.execute(delete(RequestCounter).where(RequestCounter.expires_at <= now))
        session.execute(delete(AccessSession).where(AccessSession.expires_at <= now))
    session.commit()

    if retry_after:
        raise HTTPException(429, "Too many requests. Try again shortly.",
                            headers={"Retry-After": str(retry_after)})
