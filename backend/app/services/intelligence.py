from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.enums import IncidentStatus, ReportStatus
from app.models.incident import Incident
from app.models.report import Report
from app.rag.embeddings import index_new_incident
from app.schemas.incident import IncidentCreate, IncidentDetail, InvestigatorReport


def require_report(session: Session, report_id: int) -> Report:
    report = session.get(Report, report_id)
    if report is None:
        raise HTTPException(404, "Report not found.")
    return report


def incident_detail(session: Session, incident_id: int) -> IncidentDetail:
    incident = session.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(404, "Incident not found.")
    reports = session.scalars(
        select(Report).where(Report.incident_id == incident_id).order_by(Report.id)
    )
    return IncidentDetail(
        id=incident.id, summary=incident.summary, description=incident.description, location=incident.location,
        observed_at=incident.observed_at, created_by=incident.created_by,
        created_at=incident.created_at, status=incident.status, borough=incident.borough,
        latitude=incident.latitude, longitude=incident.longitude,
        reports=[InvestigatorReport.model_validate(report) for report in reports],
    )


def create_incident(session: Session, report_id: int, data: IncidentCreate, investigator_id: int):
    report = require_report(session, report_id)
    if report.incident_id is not None:
        raise HTTPException(409, "This report is already assigned to an incident.")
    report_ids = sorted({report_id, *data.additional_report_ids})
    # Lock in ID order so overlapping groups can be checked without a partial assignment.
    selected = session.scalars(
        select(Report).where(Report.id.in_(report_ids)).order_by(Report.id)
        .with_for_update().execution_options(populate_existing=True)
    ).all()
    if len(selected) != len(report_ids):
        raise HTTPException(404, "One or more selected reports do not exist.")
    if any(item.incident_id is not None for item in selected):
        raise HTTPException(409, "One or more selected reports are already assigned.")
    values = data.model_dump(exclude_unset=True, exclude={"additional_report_ids"})
    values.setdefault("location", report.location)
    values.setdefault("observed_at", report.observed_at)
    incident = Incident(created_by=investigator_id, **values)
    session.add(incident)
    session.flush()
    for item in selected:
        item.incident_id = incident.id
        item.status = ReportStatus.ASSIGNED.value
    incident_id = incident.id
    session.commit()
    index_new_incident(session, incident_id)
    return incident_detail(session, incident_id)


def attach_report(session: Session, report_id: int, incident_id: int) -> IncidentDetail:
    require_report(session, report_id)
    incident = session.get(Incident, incident_id, with_for_update=True, populate_existing=True)
    if incident is None:
        raise HTTPException(404, "Incident not found.")
    assigned_id = session.scalar(
        update(Report).where(Report.id == report_id, Report.incident_id.is_(None))
        .values(incident_id=incident_id, status=ReportStatus.ASSIGNED.value)
        .returning(Report.id)
    )
    if assigned_id is None:
        current_incident = session.scalar(select(Report.incident_id).where(Report.id == report_id))
        if current_incident != incident_id:
            raise HTTPException(409, "This report is already assigned to a different incident.")
    else:
        incident.evidence_revision += 1
        incident.evidence_updated_at = func.now()
        incident.status = IncidentStatus.NEEDS_REASSESSMENT.value
    session.commit()
    return incident_detail(session, incident_id)
