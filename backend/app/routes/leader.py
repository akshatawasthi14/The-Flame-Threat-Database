from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from app.auth.permissions import DatabaseSession, require_role
from app.enums import Role
from app.models.incident import Incident
from app.models.user import User
from app.schemas.leader import Lead, LeadPage, LeaderFilters, LeaderIncidentDetail, LeaderIncidentPage, LeaderMap, ReassessmentRequest
from app.services.geo import heat_map
from app.services.leader import incident_page, incident_query, incident_review_detail, request_reassessment, villain_leads

router = APIRouter(prefix="/leader", tags=["Leader"])
Leader = Annotated[User, Depends(require_role(Role.LEADER, Role.ADMIN))]
RecordPath = Annotated[int, Path(gt=0, le=2147483647)]


class IncidentListQuery(LeaderFilters):
    order: Literal["newest", "oldest"] = "newest"
    offset: int = Query(0, ge=0)
    limit: int = Query(25, ge=1, le=100)


@router.get("/incidents", response_model=LeaderIncidentPage)
def incidents(leader: Leader, session: DatabaseSession, query: Annotated[IncidentListQuery, Query()]):
    return incident_page(session, query, query.order, query.offset, query.limit)


@router.get("/incidents/{incident_id}", response_model=LeaderIncidentDetail)
def detail(incident_id: RecordPath, leader: Leader, session: DatabaseSession):
    return incident_review_detail(session, incident_id)


@router.post("/incidents/{incident_id}/reassessment", response_model=LeaderIncidentDetail)
def reconsider(incident_id: RecordPath, data: ReassessmentRequest, leader: Leader, session: DatabaseSession):
    return request_reassessment(session, incident_id, leader.id, data.reason)


@router.get("/villains", response_model=LeadPage)
def villains(leader: Leader, session: DatabaseSession,
             q: Annotated[str | None, Query(max_length=100)] = None,
             offset: Annotated[int, Query(ge=0)] = 0,
             limit: Annotated[int, Query(ge=1, le=100)] = 25):
    return villain_leads(session, q, offset, limit)


@router.get("/villains/{villain_id}", response_model=Lead)
def villain_profile(villain_id: RecordPath, leader: Leader, session: DatabaseSession):
    result = villain_leads(session, None, 0, 1, villain_id=villain_id)
    if not result.leads:
        raise HTTPException(404, "Villain profile not found.")
    return result.leads[0]


@router.get("/heatmap", response_model=LeaderMap)
def map_data(leader: Leader, session: DatabaseSession, query: Annotated[LeaderFilters, Query()]):
    rows = session.scalars(incident_query(query).order_by(Incident.id).execution_options(yield_per=250))
    return heat_map(rows)
