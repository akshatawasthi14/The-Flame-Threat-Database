"""Typed queries. The language model never writes SQL; it only gets these results."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import clearance_filter
from app.models import Incident, IncidentVillain, User, Villain
from app.utils.sql import like_pattern


def count_incidents(db: Session, user: User, threat_level: str | None = None,
                    since: datetime | None = None) -> int:
    query = select(func.count(Incident.id)).where(clearance_filter(Incident, user))
    if threat_level:
        query = query.where(Incident.threat_level == threat_level)
    if since:
        query = query.where(Incident.event_time >= since)
    return db.scalar(query) or 0


def incident_trend(db: Session, user: User, window_days: int = 30) -> list[dict]:
    window_days = max(1, min(window_days, 365))
    since = datetime.now(timezone.utc) - timedelta(days=window_days)
    day = func.date(Incident.event_time)
    rows = db.execute(select(day, func.count(Incident.id))
                      .where(clearance_filter(Incident, user), Incident.event_time >= since)
                      .group_by(day).order_by(day)).all()
    return [{"date": str(d), "count": c} for d, c in rows]


def find_villain(db: Session, name: str) -> Villain | None:
    """Exact name or alias first, then a single unambiguous partial match."""
    wanted = " ".join(name.split()).lower()
    if not wanted:
        return None
    exact = db.scalar(select(Villain).where(func.lower(Villain.name) == wanted))
    if exact:
        return exact
    by_alias = [v for v in db.scalars(select(Villain)) if wanted in (a.lower() for a in v.aliases)]
    if len(by_alias) == 1:
        return by_alias[0]
    partial = db.scalars(select(Villain).where(
        Villain.name.ilike(like_pattern(wanted), escape="\\")).limit(2)).all()
    return partial[0] if len(partial) == 1 else None


def get_incident_history(db: Session, user: User, villain_id: int) -> list[dict]:
    rows = db.execute(
        select(Incident.id, Incident.title, Incident.event_time, Incident.threat_level,
               IncidentVillain.status)
        .join(IncidentVillain, IncidentVillain.incident_id == Incident.id)
        .where(IncidentVillain.villain_id == villain_id, IncidentVillain.status != "rejected",
               clearance_filter(Incident, user), clearance_filter(IncidentVillain, user))
        .order_by(Incident.event_time, Incident.id)).all()
    return [{"incident_id": r.id, "title": r.title, "event_time": r.event_time,
             "threat_level": r.threat_level, "link_status": r.status} for r in rows]
