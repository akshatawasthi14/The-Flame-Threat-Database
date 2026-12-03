from datetime import datetime, timezone
from operator import itemgetter

from app.models.incident import Incident

CONTEXT_LIMIT = 10
INVESTIGATOR_WEIGHTS = (0.40, 0.35, 0.25)
ANALYST_WEIGHTS = (0.80, 0.10, 0.10)


def location_score(query: str | None, candidate: str | None) -> float | None:
    left = (query or "").strip().lower()
    right = (candidate or "").strip().lower()
    if not left or not right:
        return None
    return float(left == right)


def time_score(query: datetime | None, candidate: datetime | None) -> float | None:
    if query is None or candidate is None:
        return None
    # SQLite returns the application's UTC timestamps without timezone information.
    if query.tzinfo is None:
        query = query.replace(tzinfo=timezone.utc)
    if candidate.tzinfo is None:
        candidate = candidate.replace(tzinfo=timezone.utc)
    hours = abs((query - candidate).total_seconds()) / 3600
    return max(0.0, 1 - hours / 24)


def rerank_incidents(
    candidates: list[Incident], content_scores: dict[int, float], location: str | None,
    observed_at: datetime | None, weights: tuple[float, float, float],
) -> list[Incident]:
    scored = []
    for incident in candidates:
        scores = (
            content_scores.get(incident.id, 0.0),
            location_score(location, incident.location),
            time_score(observed_at, incident.observed_at),
        )
        total = 0.0
        included_weight = 0.0
        for score, weight in zip(scores, weights):
            if score is not None:
                total += score * weight
                included_weight += weight
        scored.append((total / included_weight, incident.id, incident))
    scored.sort(key=itemgetter(0, 1), reverse=True)
    return [incident for _, _, incident in scored[:CONTEXT_LIMIT]]
