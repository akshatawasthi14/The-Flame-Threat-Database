from datetime import datetime, timezone

from app.enums import IncidentStatus


def update_completed_review(incident):
    if incident.analyst_reviewed:
        incident.status = IncidentStatus.REVIEWED.value


def save_link_disposition(incident, status, reason, analyst_id):
    incident.linking_status = status
    incident.link_reviewed_revision = incident.evidence_revision
    incident.link_review_reason = reason
    incident.link_reviewed_by = analyst_id
    incident.link_reviewed_at = datetime.now(timezone.utc)
    update_completed_review(incident)
