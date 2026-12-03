from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.enums import LinkingStatus, ReviewStatus, ThreatLevel
from app.schemas.incident import IncidentDetail, Match, RecordId

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class AnalystQueueItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    summary: str
    location: str | None
    status: str
    threat_level: ThreatLevel | None
    evidence_revision: int
    evidence_updated_at: datetime


class ClassificationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_revision: int = Field(ge=1)
    impact_level: int = Field(ge=1, le=10)
    energy_intensity: float = Field(ge=0, le=10)
    source_reliability: float = Field(ge=0, le=1)
    ability_category: Category
    incident_type: Category
    related_incident_ids: list[RecordId] = Field(default_factory=list, max_length=30)
    verified_report_ids: list[RecordId] = Field(default_factory=list, max_length=100)


class AssessmentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    evidence_revision: int
    suggested_level: ThreatLevel
    confidence: float
    probabilities: dict[ThreatLevel, float]
    features: dict
    model_version: str
    review_required: bool
    status: ReviewStatus
    final_level: ThreatLevel | None
    reason: str | None
    created_at: datetime
    reviewed_at: datetime | None
    reviewed_by: int | None


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["confirmed", "rejected"]
    reason: Reason


class AssessmentReview(ReviewInput):
    final_level: ThreatLevel | None = None

    @model_validator(mode="after")
    def check_level(self):
        if (self.decision == "confirmed") != (self.final_level is not None):
            raise ValueError("Specify a final level when confirming an assessment.")
        return self


class VillainView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    aliases: list[str]
    abilities: list[str]
    affiliations: list[str]
    characteristics: str
    last_location: str | None
    status: str


class LinkView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    villain: VillainView
    evidence_revision: int
    status: ReviewStatus
    source: str
    reason: str
    evidence_incident_ids: list[int]
    evidence_report_ids: list[int]
    review_reason: str | None
    reviewed_at: datetime | None
    reviewed_by: int | None


class AnalystDetail(IncidentDetail):
    evidence_revision: int
    reviewed_revision: int | None
    threat_level: ThreatLevel | None
    classification_current: bool
    analyst_reviewed: bool
    current_linking_status: LinkingStatus
    linking_status: LinkingStatus
    link_review_reason: str | None
    reassessment_reason: str | None
    assessments: list[AssessmentView]
    links: list[LinkView]


class LinkingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_revision: int = Field(ge=1)


class LinkDisposition(LinkingInput):
    status: Literal["linked", "unknown", "unlinked"]
    reason: Reason


class LinkingSuggestions(BaseModel):
    related_incidents: list[Match]
    links: list[LinkView]
