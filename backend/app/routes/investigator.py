from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select

from app.auth.permissions import DatabaseSession, require_role
from app.auth.rate_limit import Limit, charge
from app.enums import Role
from app.models.report import Report
from app.models.user import User
from app.rag.assistant import find_matches
from app.schemas.incident import IncidentAssignment, IncidentCreate, IncidentDetail, InvestigatorReport, ReportMatches
from app.services.intelligence import attach_report, create_incident, incident_detail, require_report

router = APIRouter(prefix="/investigator", tags=["Investigator"])
Investigator = Annotated[User, Depends(require_role(Role.INVESTIGATOR))]
RecordPath = Annotated[int, Path(gt=0, le=2147483647)]


@router.get("/reports", response_model=list[InvestigatorReport])
def incoming_reports(
    investigator: Investigator,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    before_id: Annotated[int | None, Query(gt=0, le=2147483647)] = None,
):
    query = select(Report).where(Report.incident_id.is_(None))
    if before_id is not None:
        query = query.where(Report.id < before_id)
    return session.scalars(query.order_by(Report.id.desc()).limit(limit)).all()


@router.get("/reports/{report_id}", response_model=InvestigatorReport)
def report_detail(report_id: RecordPath, investigator: Investigator, session: DatabaseSession):
    return require_report(session, report_id)


@router.post("/reports/{report_id}/matches", response_model=ReportMatches)
def related_records(
    report_id: RecordPath,
    investigator: Investigator,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
):
    charge(session, Limit("groq-search", str(investigator.id), 18, 60))
    return find_matches(session, require_report(session, report_id), limit)


@router.post("/reports/{report_id}/incident", response_model=IncidentDetail, status_code=201)
def create_from_report(
    report_id: RecordPath, data: IncidentCreate, investigator: Investigator, session: DatabaseSession,
):
    return create_incident(session, report_id, data, investigator.id)


@router.put("/reports/{report_id}/incident", response_model=IncidentDetail)
def attach_to_incident(
    report_id: RecordPath, data: IncidentAssignment, investigator: Investigator, session: DatabaseSession,
):
    return attach_report(session, report_id, data.incident_id)


@router.get("/incidents/{incident_id}", response_model=IncidentDetail)
def get_incident(incident_id: RecordPath, investigator: Investigator, session: DatabaseSession):
    return incident_detail(session, incident_id)
