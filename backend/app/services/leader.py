from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.enums import IncidentStatus, LinkingStatus, ReviewStatus
from app.models.incident import Incident
from app.models.link import IncidentVillain
from app.models.villain import Villain
from app.schemas.leader import Lead, LeadPage, LeaderIncident, LeaderIncidentDetail, LeaderIncidentPage
from app.schemas.incident import IncidentDetail
from app.services.geo import PLACES, incident_borough
from app.services.reviews import analyst_detail, require_incident


def incident_query(filters):
    query = select(Incident)
    if filters.q and (value := filters.q.strip().lower()):
        query = query.where(func.lower(Incident.location).contains(value, autoescape=True))
    if filters.borough:
        aliases = [location for location, place in PLACES.items() if place[0] == filters.borough]
        query = query.where(or_(
            Incident.borough == filters.borough.value,
            and_(Incident.borough.is_(None), func.lower(func.trim(Incident.location)).in_(aliases)),
        ))
    if filters.threat_level:
        query = query.where(Incident.threat_level == filters.threat_level.value)
    if filters.linking_status == LinkingStatus.PENDING:
        query = query.where(Incident.link_reviewed_revision.is_distinct_from(Incident.evidence_revision))
    elif filters.linking_status:
        query = query.where(Incident.link_reviewed_revision == Incident.evidence_revision,
                            Incident.linking_status == filters.linking_status.value)
    if filters.review == "reviewed":
        query = query.where(Incident.status == IncidentStatus.REVIEWED.value)
    elif filters.review == "pending":
        query = query.where(Incident.status != IncidentStatus.REVIEWED.value)
    elif filters.review == "reassessment":
        query = query.where(Incident.status == IncidentStatus.NEEDS_REASSESSMENT.value)
    if filters.observed_from:
        query = query.where(Incident.observed_at >= filters.observed_from)
    if filters.observed_until:
        query = query.where(Incident.observed_at < filters.observed_until)
    if filters.villain_id:
        query = query.where(Incident.linking_status == LinkingStatus.LINKED.value, select(IncidentVillain.id).where(
            IncidentVillain.incident_id == Incident.id, IncidentVillain.villain_id == filters.villain_id,
            IncidentVillain.status == ReviewStatus.CONFIRMED.value,
        ).exists())
    return query


def villain_labels(session, cases):
    labels = defaultdict(list)
    active = {row.id: row.current_linking_status == LinkingStatus.LINKED.value for row in cases}
    if cases:
        query = (
            select(IncidentVillain.incident_id, Villain.id, Villain.name)
            .join(Villain, Villain.id == IncidentVillain.villain_id)
            .where(IncidentVillain.incident_id.in_(active), IncidentVillain.status == ReviewStatus.CONFIRMED.value)
            .order_by(Villain.name)
        )
        for case_id, villain_id, name in session.execute(query):
            labels[case_id].append({"id": villain_id, "name": name, "current": active[case_id]})
    return labels


def list_row(incident, villains):
    return LeaderIncident(
        id=incident.id, summary=incident.summary, location=incident.location,
        borough=incident_borough(incident), observed_at=incident.observed_at, created_at=incident.created_at,
        status=incident.status, evidence_revision=incident.evidence_revision, threat_level=incident.threat_level,
        classification_current=incident.classification_current, analyst_reviewed=incident.analyst_reviewed,
        needs_reassessment=incident.needs_reassessment, linking_status=incident.current_linking_status,
        last_linking_status=incident.linking_status, villains=villains,
    )


def incident_page(session: Session, filters, order, offset, limit):
    query = incident_query(filters)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    dates = Incident.observed_at.desc() if order == "newest" else Incident.observed_at.asc()
    incidents = list(session.scalars(query.order_by(dates.nulls_last(), Incident.id.desc()).offset(offset).limit(limit)))
    labels = villain_labels(session, incidents)
    return LeaderIncidentPage(total=total, incidents=[list_row(row, labels[row.id]) for row in incidents])


def incident_review_detail(session: Session, incident_id: int):
    incident = require_incident(session, incident_id)
    detail = analyst_detail(session, incident_id)
    return LeaderIncidentDetail(
        **detail.model_dump(include=set(IncidentDetail.model_fields)),
        review=list_row(incident, villain_labels(session, [incident])[incident_id]),
        confirmed_links=[link for link in detail.links if link.status == ReviewStatus.CONFIRMED],
        assessments=[item for item in detail.assessments if item.status == ReviewStatus.CONFIRMED],
        linking_reason=incident.link_review_reason, reassessment_reason=incident.reassessment_reason,
    )


def villain_leads(session: Session, q, offset, limit, *, villain_id=None):
    current = case((Incident.link_reviewed_revision == Incident.evidence_revision, 1), else_=0)
    history = (
        select(IncidentVillain.villain_id.label("villain_id"),
               func.count(Incident.id).label("incident_count"),
               func.sum(current).label("current_count"),
               func.max(Incident.observed_at).label("latest"))
        .join(Incident, Incident.id == IncidentVillain.incident_id)
        .where(IncidentVillain.status == ReviewStatus.CONFIRMED.value,
               Incident.linking_status == LinkingStatus.LINKED.value)
        .group_by(IncidentVillain.villain_id).subquery()
    )
    query = select(Villain)
    if villain_id is not None:
        query = query.where(Villain.id == villain_id)
    if q and (value := q.strip().lower()):
        query = query.where(func.lower(Villain.name).contains(value, autoescape=True))
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    query = query.add_columns(
        func.coalesce(history.c.incident_count, 0).label("cases"),
        func.coalesce(history.c.current_count, 0).label("current_cases"),
        history.c.latest,
    ).outerjoin(history, history.c.villain_id == Villain.id)
    rows = session.execute(query.order_by(history.c.incident_count.desc().nulls_last(),
                                         history.c.latest.desc().nulls_last(), Villain.name)
                           .offset(offset).limit(limit))
    return LeadPage(total=total, leads=[
        Lead(villain=villain, incident_count=count, current_incident_count=current_count, latest_observed_at=latest)
        for villain, count, current_count, latest in rows
    ])


def request_reassessment(session: Session, incident_id: int, leader_id: int, reason: str):
    incident = require_incident(session, incident_id, lock=True)
    incident.status = IncidentStatus.NEEDS_REASSESSMENT.value
    incident.reviewed_revision = None
    incident.link_reviewed_revision = None
    now = datetime.now(timezone.utc)
    incident.reassessment_requested_by = leader_id
    incident.reassessment_requested_at = now
    incident.reassessment_reason = reason
    session.commit()
    return incident_review_detail(session, incident_id)
