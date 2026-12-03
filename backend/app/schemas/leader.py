from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.enums import Borough, LinkingStatus, ThreatLevel
from app.schemas.analyst import AssessmentView, LinkView, Reason, VillainView
from app.schemas.incident import IncidentDetail, RecordId


class LeaderFilters(BaseModel):
    q: str | None = Field(default=None, max_length=250)
    borough: Borough | None = None
    threat_level: ThreatLevel | None = None
    linking_status: LinkingStatus | None = None
    review: Literal["all", "reviewed", "pending", "reassessment"] = "all"
    villain_id: RecordId | None = None
    observed_from: AwareDatetime | None = None
    observed_until: AwareDatetime | None = None


class LinkedVillain(BaseModel):
    id: int
    name: str
    current: bool


class LeaderIncident(BaseModel):
    id: int
    summary: str
    location: str | None
    borough: Borough | None
    observed_at: datetime | None
    created_at: datetime
    status: str
    evidence_revision: int
    threat_level: ThreatLevel | None
    classification_current: bool
    analyst_reviewed: bool
    needs_reassessment: bool
    linking_status: LinkingStatus
    last_linking_status: LinkingStatus
    villains: list[LinkedVillain]


class LeaderIncidentPage(BaseModel):
    total: int
    incidents: list[LeaderIncident]


class LeaderIncidentDetail(IncidentDetail):
    review: LeaderIncident
    confirmed_links: list[LinkView]
    assessments: list[AssessmentView]
    linking_reason: str | None
    reassessment_reason: str | None


class Lead(BaseModel):
    villain: VillainView
    incident_count: int
    current_incident_count: int
    latest_observed_at: datetime | None


class LeadPage(BaseModel):
    total: int
    leads: list[Lead]


class ReassessmentRequest(BaseModel):
    reason: Reason


Band = Literal["low", "moderate", "high", "unclassified"]


class MapPoint(BaseModel):
    incident_id: int
    location: str | None
    latitude: float
    longitude: float
    precision: Literal["recorded", "approximate"]
    band: Band
    needs_reassessment: bool


class MapZone(BaseModel):
    id: str
    south: float
    west: float
    north: float
    east: float
    band: Band
    count: int
    reassessment_count: int


class LeaderMap(BaseModel):
    points: list[MapPoint]
    zones: list[MapZone]
    unmapped_count: int
