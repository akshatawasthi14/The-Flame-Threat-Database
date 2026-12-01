"""The four pattern detectors as pure functions: incidents in, alert candidates out."""
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.config import Settings
from app.enums import AlertType
from app.services.geo import haversine_km


@dataclass(frozen=True)
class Event:
    id: int
    event_time: datetime
    lat: float | None
    lng: float | None
    ability_tags: tuple[str, ...]
    clearance: int = 1


@dataclass(frozen=True)
class Candidate:
    type: str
    dedupe_key: str
    description: str
    incident_ids: list[int]
    clearance: int


def _candidate(kind, key, description, events) -> Candidate:
    return Candidate(str(kind), f"{kind}:{key}", description, sorted(e.id for e in events),
                     max(e.clearance for e in events))


def _recent(events, anchor: Event, days: int) -> list[Event]:
    start = anchor.event_time - timedelta(days=days)
    return [e for e in events if start <= e.event_time <= anchor.event_time]


def _week(moment: datetime) -> str:
    year, week, _ = moment.isocalendar()
    return f"{year}-W{week:02d}"


def repeated_location(anchor, events, s: Settings):
    if anchor.lat is None or anchor.lng is None:
        return []
    near = [e for e in _recent(events, anchor, s.location_window_days)
            if e.lat is not None and e.lng is not None
            and haversine_km(anchor.lat, anchor.lng, e.lat, e.lng) <= s.location_radius_km]
    if len(near) < s.location_min_incidents:
        return []
    key = f"{anchor.lat:.2f},{anchor.lng:.2f}:{_week(anchor.event_time)}"
    return [_candidate(AlertType.REPEATED_LOCATION, key,
                       f"{len(near)} incidents within {s.location_radius_km:g} km in "
                       f"{s.location_window_days} days", near)]


def repeated_ability(anchor, events, s: Settings):
    recent = _recent(events, anchor, s.ability_window_days)
    out = []
    for tag in sorted(set(anchor.ability_tags)):
        matching = [e for e in recent if tag in e.ability_tags]
        if len(matching) >= s.ability_min_incidents:
            out.append(_candidate(AlertType.REPEATED_ABILITY, f"{tag}:{_week(anchor.event_time)}",
                                  f"Ability '{tag}' seen in {len(matching)} incidents", matching))
    return out


def timing_cluster(anchor, events, s: Settings):
    zone = ZoneInfo(s.alert_timezone)

    def minute_of_day(event):
        local = event.event_time.astimezone(zone)
        return local.hour * 60 + local.minute

    span = s.timing_span_hours * 60
    recent = _recent(events, anchor, s.timing_window_days)
    here = minute_of_day(anchor)
    best, best_start = [], here
    # slide a window that must contain the new incident; modulo handles midnight
    for candidate in recent:
        start = minute_of_day(candidate)
        if (here - start) % 1440 > span:
            continue
        group = [e for e in recent if (minute_of_day(e) - start) % 1440 <= span]
        if len(group) > len(best):
            best, best_start = group, start
    if len(best) < s.timing_min_incidents:
        return []
    key = f"{best_start // 60:02d}h:{_week(anchor.event_time)}"
    return [_candidate(AlertType.TIMING_CLUSTER, key,
                       f"{len(best)} incidents in a {s.timing_span_hours}-hour time-of-day window "
                       f"starting {best_start // 60:02d}:{best_start % 60:02d}", best)]


def frequency_spike(anchor, events, s: Settings):
    zone = ZoneInfo(s.alert_timezone)
    today = anchor.event_time.astimezone(zone).date()
    by_day: dict = {}
    for event in events:
        by_day.setdefault(event.event_time.astimezone(zone).date(), []).append(event)
    todays = by_day.get(today, [])
    # days with no incidents count as zero in the baseline
    baseline = [len(by_day.get(today - timedelta(days=i), [])) for i in range(1, s.spike_baseline_days + 1)]
    limit = statistics.fmean(baseline) + s.spike_sigma * statistics.pstdev(baseline)
    if len(todays) < s.spike_min_incidents or len(todays) <= limit:
        return []
    return [_candidate(AlertType.FREQUENCY_SPIKE, today.isoformat(),
                       f"{len(todays)} incidents on {today.isoformat()} (usual upper limit {limit:.1f})",
                       todays)]


def run_detectors(anchor: Event, events: list[Event], settings: Settings) -> list[Candidate]:
    found: list[Candidate] = []
    for detector in (repeated_location, repeated_ability, timing_cluster, frequency_spike):
        found += detector(anchor, events, settings)
    return found
