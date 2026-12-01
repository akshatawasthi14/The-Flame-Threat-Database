"""Database side of pattern alerts. Runs in the background after an incident is saved."""
from datetime import timedelta

from sqlalchemy import func, literal_column, select
from sqlalchemy.dialects.postgresql import insert

from app.config import get_settings
from app.database import SessionLocal
from app.models import Alert, Incident
from app.services.detectors import Event, run_detectors
from app.utils.logging import get_logger

log = get_logger("alerts")


def _event(row: Incident) -> Event:
    return Event(row.id, row.event_time, row.lat, row.lng, tuple(row.ability_tags), row.clearance)


def run_for_incident(incident_id: int) -> None:
    """Owns its session (the request's is closed by now). A failure here is logged and
    never affects the incident that was already saved."""
    settings = get_settings()
    try:
        with SessionLocal() as db:
            anchor = db.get(Incident, incident_id)
            if anchor is None:
                return
            window = max(settings.location_window_days, settings.ability_window_days,
                         settings.timing_window_days, settings.spike_baseline_days) + 2
            rows = db.scalars(select(Incident).where(
                Incident.event_time >= anchor.event_time - timedelta(days=window),
                Incident.event_time <= anchor.event_time + timedelta(days=1))).all()
            for item in run_detectors(_event(anchor), [_event(r) for r in rows], settings):
                statement = insert(Alert).values(
                    type=item.type, dedupe_key=item.dedupe_key, description=item.description,
                    incident_ids=item.incident_ids, clearance=item.clearance)
                # same pattern again: merge ids instead of creating a duplicate alert
                merged = literal_column("(SELECT array_agg(DISTINCT x ORDER BY x) "
                              "FROM unnest(alerts.incident_ids || excluded.incident_ids) AS x)")
                db.execute(statement.on_conflict_do_update(
                    index_elements=[Alert.dedupe_key],
                    set_={"incident_ids": merged,
                          "description": statement.excluded.description,
                          "clearance": func.greatest(Alert.clearance, statement.excluded.clearance)}))
            db.commit()
    except Exception:
        log.exception("pattern detection failed for incident %s", incident_id)
