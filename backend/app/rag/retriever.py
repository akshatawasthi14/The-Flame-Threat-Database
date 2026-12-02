import re
from datetime import timedelta

from sqlalchemy import Text, func, literal_column, or_, select, type_coerce
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.report import Report

CANDIDATE_LIMIT = 24
STOP_WORDS = frozenset("about after again been before from have near only said that their them then there these they this those very were what when where which while will with would".split())


def candidates_for_report(session: Session, report: Report) -> list[Incident]:
    return shortlist_incidents(session, report.account, report.location, report.observed_at)


def search_terms(value):
    terms = list(dict.fromkeys(re.findall(r"[^\W_]{4,}", value.lower())))
    return [term[:40] for term in terms if term not in STOP_WORDS][:20]


def shortlist_incidents(session, search_text, location, observed_at, *, exclude_id=None):
    base = select(Incident)
    if exclude_id is not None:
        base = base.where(Incident.id != exclude_id)
    recent = list(session.scalars(base.order_by(Incident.id.desc()).limit(CANDIDATE_LIMIT + 1)))
    if len(recent) <= CANDIDATE_LIMIT:
        return recent

    terms = search_terms(search_text)
    textual_matches = []
    if terms and session.get_bind().dialect.name == "postgresql":
        # This expression matches the GIN index in migration 002.
        config = literal_column("'simple'::regconfig")
        content = func.coalesce(Incident.description, literal_column("''")) + literal_column("' '") + Incident.summary
        document = func.to_tsvector(config, content)
        keywords = func.plainto_tsquery(config, terms[0])
        for term in terms[1:]:
            keywords = keywords.op("||")(func.plainto_tsquery(config, term))
        query = base.where(document.bool_op("@@")(keywords)).order_by(
            func.ts_rank(document, keywords).desc(), Incident.id.desc(),
        )
        textual_matches = list(session.scalars(query.limit(14)))
    elif terms:
        content = type_coerce(func.lower(func.coalesce(Incident.description, "") + " " + Incident.summary), Text())
        query = base.where(or_(*(content.contains(term, autoescape=True) for term in terms)))
        textual_matches = list(session.scalars(query.order_by(Incident.id.desc()).limit(14)))

    context_conditions = []
    if location and location.strip():
        context_conditions.append(func.lower(func.trim(Incident.location)) == location.strip().lower())
    if observed_at:
        window = timedelta(hours=24)
        context_conditions.append(Incident.observed_at.between(observed_at - window, observed_at + window))
    contextual_matches = []
    if context_conditions:
        query = base.where(or_(*context_conditions)).order_by(Incident.id.desc()).limit(8)
        contextual_matches = list(session.scalars(query))

    combined = {incident.id: incident for incident in [*textual_matches, *contextual_matches, *recent]}
    return list(combined.values())[:CANDIDATE_LIMIT]
