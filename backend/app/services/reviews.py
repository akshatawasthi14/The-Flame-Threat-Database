from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import LinkingStatus, ReviewStatus
from app.ml.classifier import predict_threat
from app.models.incident import Incident
from app.models.link import IncidentVillain
from app.models.report import Report
from app.models.threat_assessment import ThreatAssessment
from app.models.villain import Villain
from app.schemas.analyst import AnalystDetail, AssessmentReview, ClassificationInput, LinkDisposition, LinkView, ReviewInput
from app.services.intelligence import incident_detail
from app.services.state import save_link_disposition, update_completed_review


def require_incident(session: Session, incident_id: int, *, lock=False) -> Incident:
    incident = session.get(Incident, incident_id, with_for_update=lock, populate_existing=lock)
    if incident is None:
        raise HTTPException(404, "Incident not found.")
    return incident


def check_revision(incident: Incident, revision: int):
    if incident.evidence_revision != revision:
        raise HTTPException(409, "Evidence changed. Reload the incident before reviewing it.")


def link_view(link, villain):
    fields = {key: getattr(link, key) for key in LinkView.model_fields if key != "villain"}
    return LinkView(villain=villain, **fields)


def get_links(session: Session, incident: Incident):
    query = (
        select(IncidentVillain, Villain)
        .join(Villain, Villain.id == IncidentVillain.villain_id)
        .where(IncidentVillain.incident_id == incident.id)
        .order_by(IncidentVillain.id)
    )
    return [link_view(link, villain) for link, villain in session.execute(query)]


def analyst_detail(session: Session, incident_id: int):
    incident = require_incident(session, incident_id)
    details = incident_detail(session, incident_id)
    assessments = list(session.scalars(select(ThreatAssessment)
                       .where(ThreatAssessment.incident_id == incident_id)
                       .order_by(ThreatAssessment.id.desc())))
    return AnalystDetail(
        **details.model_dump(), evidence_revision=incident.evidence_revision,
        reviewed_revision=incident.reviewed_revision, threat_level=incident.threat_level,
        classification_current=incident.classification_current, analyst_reviewed=incident.analyst_reviewed,
        current_linking_status=incident.current_linking_status, linking_status=incident.linking_status,
        link_review_reason=incident.link_review_reason, reassessment_reason=incident.reassessment_reason,
        assessments=assessments, links=get_links(session, incident),
    )


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def create_assessment(session: Session, incident_id: int, data: ClassificationInput, analyst_id: int):
    incident = require_incident(session, incident_id, lock=True)
    check_revision(incident, data.evidence_revision)
    related_ids = set(data.related_incident_ids)
    verified_ids = set(data.verified_report_ids)
    if incident_id in related_ids:
        raise HTTPException(422, "A case cannot count as its own related incident.")
    related = list(session.scalars(select(Incident).where(Incident.id.in_(related_ids)))) if related_ids else []
    if len(related) != len(related_ids):
        raise HTTPException(422, "One or more related incidents do not exist.")
    valid_report_ids = set(session.scalars(select(Report.id).where(
        Report.incident_id == incident_id, Report.id.in_(verified_ids),
    ))) if verified_ids else set()
    if valid_report_ids != verified_ids:
        raise HTTPException(422, "Verified report IDs must belong to this incident.")

    anchor = utc(incident.observed_at) if incident.observed_at else None
    frequency = sum(
        anchor is not None and item.observed_at is not None
        and anchor - timedelta(days=7) <= utc(item.observed_at) <= anchor for item in related
    )
    features = {
        "impact_level": data.impact_level, "energy_intensity": data.energy_intensity,
        "source_reliability": data.source_reliability,
        "ability_category": data.ability_category.lower().replace(" ", "_"),
        "incident_type": data.incident_type.lower().replace(" ", "_"),
        "previous_related_incidents": len(related), "incident_frequency_7d": frequency,
        "verified_evidence_count": len(valid_report_ids),
    }
    assessment = ThreatAssessment(
        incident_id=incident_id, evidence_revision=incident.evidence_revision, created_by=analyst_id,
        features={**features, "related_incident_ids": sorted(related_ids), "verified_report_ids": sorted(verified_ids)},
        **predict_threat(features),
    )
    session.add(assessment)
    session.commit()
    session.refresh(assessment)
    return assessment


def review_assessment(session: Session, incident_id: int, assessment_id: int, data: AssessmentReview, analyst_id: int):
    incident = require_incident(session, incident_id, lock=True)
    assessment = session.get(ThreatAssessment, assessment_id)
    if assessment is None or assessment.incident_id != incident_id:
        raise HTTPException(404, "Assessment not found.")
    if assessment.status != ReviewStatus.SUGGESTED.value:
        raise HTTPException(409, "This assessment has already been reviewed.")
    # Stale suggestions may be dismissed but cannot be confirmed.
    if data.decision == ReviewStatus.CONFIRMED.value:
        check_revision(incident, assessment.evidence_revision)
        incident.threat_level = data.final_level.value
        incident.reviewed_revision = incident.evidence_revision
        update_completed_review(incident)
        assessment.final_level = data.final_level.value
    assessment.status = data.decision
    assessment.reason = data.reason
    assessment.reviewed_at = datetime.now(timezone.utc)
    assessment.reviewed_by = analyst_id
    session.commit()
    session.refresh(assessment)
    return assessment


def review_link(session: Session, incident_id: int, link_id: int, data: ReviewInput, analyst_id: int):
    incident = require_incident(session, incident_id, lock=True)
    link = session.get(IncidentVillain, link_id)
    if link is None or link.incident_id != incident_id:
        raise HTTPException(404, "Villain suggestion not found.")
    if link.status != ReviewStatus.SUGGESTED.value:
        raise HTTPException(409, "This suggestion has already been reviewed.")
    if data.decision == ReviewStatus.CONFIRMED.value:
        check_revision(incident, link.evidence_revision)
        save_link_disposition(incident, LinkingStatus.LINKED.value, data.reason, analyst_id)
    link.status = data.decision
    link.review_reason = data.reason
    link.reviewed_at = datetime.now(timezone.utc)
    link.reviewed_by = analyst_id
    session.commit()
    return link_view(link, session.get(Villain, link.villain_id))


def set_link_disposition(session: Session, incident_id: int, data: LinkDisposition, analyst_id: int):
    incident = require_incident(session, incident_id, lock=True)
    check_revision(incident, data.evidence_revision)
    if data.status == LinkingStatus.LINKED.value:
        confirmed = session.scalar(select(IncidentVillain.id).where(
            IncidentVillain.incident_id == incident_id, IncidentVillain.status == ReviewStatus.CONFIRMED.value,
        ).limit(1))
        if confirmed is None:
            raise HTTPException(409, "Confirm at least one villain link before marking the incident linked.")
    save_link_disposition(incident, data.status, data.reason, analyst_id)
    session.commit()
    return analyst_detail(session, incident_id)
