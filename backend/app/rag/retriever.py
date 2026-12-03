import re
from datetime import datetime, timedelta

from sqlalchemy import Select, Text, case, func, literal_column, or_, select, type_coerce
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.rag.embeddings import IncidentEmbedding, matching_embeddings

CANDIDATE_LIMIT = 24
STOP_WORDS = frozenset((
    "about after again and been before but for from had has have her him his near not only our out "
    "said she than that the their them then there these they this those too very was were what when "
    "where which while who will with would you your"
).split())


def search_terms(value: str) -> list[str]:
    terms = dict.fromkeys(re.findall(r"[^\W_]{3,}", value.lower()))
    return [term[:40] for term in terms if term not in STOP_WORDS][:20]


def incident_query(exclude_id: int | None = None) -> Select:
    query = select(Incident)
    if exclude_id is not None:
        query = query.where(Incident.id != exclude_id)
    return query


def contextual_candidates(
    session: Session, base: Select, location: str | None, observed_at: datetime | None, limit: int,
) -> list[Incident]:
    conditions = []
    if location and location.strip():
        same_place = func.lower(func.trim(Incident.location, " \t\r\n")) == location.strip().lower()
        conditions.append(same_place)
    if observed_at:
        window = timedelta(hours=24)
        nearby_time = Incident.observed_at.between(observed_at - window, observed_at + window)
        conditions.append(nearby_time)
    if not conditions:
        return []

    # Cases with both contextual signals enter the pool before cases with only one.
    matches = sum(case((condition, 1), else_=0) for condition in conditions)
    query = base.where(or_(*conditions)).order_by(matches.desc(), Incident.id.desc()).limit(limit)
    return list(session.scalars(query))


def combine_candidates(
    session: Session, base: Select, primary: list[Incident], context: list[Incident],
) -> list[Incident]:
    combined = {incident.id: incident for incident in [*primary, *context]}
    remaining = CANDIDATE_LIMIT - len(combined)
    if remaining > 0:
        recent = base.where(Incident.id.not_in(combined)).order_by(Incident.id.desc()).limit(remaining)
        for incident in session.scalars(recent):
            combined[incident.id] = incident
    return list(combined.values())


def keyword_candidates(
    session: Session, search_text: str, location: str | None, observed_at: datetime | None,
    *, exclude_id: int | None = None,
) -> tuple[list[Incident], dict[int, float]]:
    base = incident_query(exclude_id)
    terms = search_terms(search_text)
    textual = []
    rank = None
    if terms and session.get_bind().dialect.name == "postgresql":
        # Keep this expression identical to the GIN index in migration 002.
        config = literal_column("'simple'::regconfig")
        content = func.coalesce(Incident.description, literal_column("''")) + literal_column("' '") + Incident.summary
        document = func.to_tsvector(config, content)
        keywords = func.plainto_tsquery(config, terms[0])
        for term in terms[1:]:
            keywords = keywords.op("||")(func.plainto_tsquery(config, term))
        rank = func.ts_rank(document, keywords)
        matches = base.where(document.bool_op("@@")(keywords))
        textual = list(session.scalars(matches.order_by(rank.desc(), Incident.id.desc()).limit(14)))
    elif terms:
        # SQLite tests use a small substring-based approximation of PostgreSQL search.
        content = type_coerce(func.lower(func.coalesce(Incident.description, "") + " " + Incident.summary), Text())
        contains_terms = [content.contains(term, autoescape=True) for term in terms]
        rank = sum(case((contains, 1), else_=0) for contains in contains_terms)
        matches = base.where(or_(*contains_terms))
        textual = list(session.scalars(matches.order_by(rank.desc(), Incident.id.desc()).limit(14)))

    context = contextual_candidates(session, base, location, observed_at, limit=8)
    candidates = combine_candidates(session, base, textual, context)
    if not candidates or rank is None:
        return candidates, {}

    # Compute the same keyword score for context and fallback candidates too.
    ids = [incident.id for incident in candidates]
    ranks = dict(session.execute(select(Incident.id, rank).where(Incident.id.in_(ids))).all())
    highest = max(ranks.values(), default=0)
    scores = {incident_id: score / highest for incident_id, score in ranks.items()} if highest else {}
    return candidates, scores


def has_indexed_history(session: Session, model: str, exclude_id: int) -> bool:
    if session.get_bind().dialect.name != "postgresql":
        return False
    query = select(IncidentEmbedding.incident_id).where(
        IncidentEmbedding.incident_id != exclude_id, *matching_embeddings(model),
    ).limit(1)
    return session.scalar(query) is not None


def cosine_score(distance: float) -> float:
    # Cosine similarity is 1 - distance. Negative similarities count as zero.
    return min(1.0, max(0.0, 1.0 - distance))


def semantic_candidates(
    session: Session, query_vector: list[float] | None, model: str, location: str | None,
    observed_at: datetime | None, *, exclude_id: int,
) -> tuple[list[Incident], dict[int, float]]:
    base = incident_query(exclude_id)
    nearest = []
    scores = {}
    if query_vector is not None:
        distance = IncidentEmbedding.embedding.cosine_distance(query_vector)
        query = base.join(IncidentEmbedding).where(*matching_embeddings(model))
        query = query.add_columns(distance).order_by(distance, Incident.id.desc()).limit(20)
        for incident, value in session.execute(query):
            nearest.append(incident)
            scores[incident.id] = cosine_score(value)

    context = contextual_candidates(session, base, location, observed_at, limit=4)
    candidates = combine_candidates(session, base, nearest, context)
    if query_vector is not None:
        missing_scores = [incident.id for incident in candidates if incident.id not in scores]
        if missing_scores:
            query = select(IncidentEmbedding.incident_id, distance).where(
                IncidentEmbedding.incident_id.in_(missing_scores), *matching_embeddings(model),
            )
            for incident_id, value in session.execute(query):
                scores[incident_id] = cosine_score(value)
    return candidates, scores
