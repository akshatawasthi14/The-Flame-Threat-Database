from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import case, select

from app.auth.permissions import DatabaseSession, require_role
from app.auth.rate_limit import Limit, charge
from app.enums import IncidentStatus, Role
from app.models.incident import Incident
from app.models.user import User
from app.rag.linking import suggest_links
from app.schemas.analyst import (AnalystDetail, AnalystQueueItem, AssessmentReview, AssessmentView,
                                 ClassificationInput, LinkDisposition, LinkingInput, LinkingSuggestions, LinkView,
                                 ReviewInput)
from app.services.reviews import analyst_detail, create_assessment, review_assessment, review_link, set_link_disposition

router = APIRouter(prefix="/analyst", tags=["Analyst"])
Analyst = Annotated[User, Depends(require_role(Role.ANALYST, Role.ADMIN))]
RecordPath = Annotated[int, Path(gt=0, le=2147483647)]


@router.get("/incidents", response_model=list[AnalystQueueItem])
def queue(
    analyst: Analyst,
    session: DatabaseSession,
    state: Literal["pending", "reviewed", "all"] = "pending",
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    query = select(Incident)
    if state == "pending":
        query = query.where(Incident.status.in_([IncidentStatus.AWAITING_ANALYSIS, IncidentStatus.NEEDS_REASSESSMENT]))
    elif state == "reviewed":
        query = query.where(Incident.status == IncidentStatus.REVIEWED)
    queue_time = case(
        (Incident.reassessment_requested_at > Incident.evidence_updated_at, Incident.reassessment_requested_at),
        else_=Incident.evidence_updated_at,
    )
    return session.scalars(query.order_by(queue_time.desc(), Incident.id.desc())
                           .offset(offset).limit(limit)).all()


@router.get("/incidents/{incident_id}", response_model=AnalystDetail)
def detail(incident_id: RecordPath, analyst: Analyst, session: DatabaseSession):
    return analyst_detail(session, incident_id)


@router.post("/incidents/{incident_id}/assessments", response_model=AssessmentView, status_code=201)
def classify(incident_id: RecordPath, data: ClassificationInput, analyst: Analyst, session: DatabaseSession):
    return create_assessment(session, incident_id, data, analyst.id)


@router.post("/incidents/{incident_id}/assessments/{assessment_id}/review", response_model=AssessmentView)
def assess(incident_id: RecordPath, assessment_id: RecordPath, data: AssessmentReview,
           analyst: Analyst, session: DatabaseSession):
    return review_assessment(session, incident_id, assessment_id, data, analyst.id)


@router.post("/incidents/{incident_id}/link-suggestions", response_model=LinkingSuggestions)
def search_links(incident_id: RecordPath, data: LinkingInput, analyst: Analyst, session: DatabaseSession):
    charge(session, Limit("groq-search", str(analyst.id), 18, 60))
    return suggest_links(session, incident_id, data.evidence_revision)


@router.post("/incidents/{incident_id}/links/{link_id}/review", response_model=LinkView)
def link(incident_id: RecordPath, link_id: RecordPath, data: ReviewInput, analyst: Analyst, session: DatabaseSession):
    return review_link(session, incident_id, link_id, data, analyst.id)


@router.put("/incidents/{incident_id}/linking-status", response_model=AnalystDetail)
def disposition(incident_id: RecordPath, data: LinkDisposition, analyst: Analyst, session: DatabaseSession):
    return set_link_disposition(session, incident_id, data, analyst.id)
