from datetime import datetime

from app.enums import AlertStatus
from app.schemas.common import RequestModel, ResponseModel


class LinkOut(ResponseModel):
    id: int
    incident_id: int
    villain_id: int
    status: str
    source: str
    evidence_report_ids: list[int]
    reviewed_by: int | None
    reviewed_at: datetime | None


class AssessmentOut(ResponseModel):
    id: int
    incident_id: int
    suggested_level: str
    confidence: float
    reason: str
    model_version: str
    review_required: bool
    review_status: str
    reviewed_by: int | None
    reviewed_at: datetime | None


class PendingReviews(ResponseModel):
    links: list[LinkOut]
    assessments: list[AssessmentOut]


class AlertOut(ResponseModel):
    id: int
    type: str
    description: str
    incident_ids: list[int]
    status: str
    created_at: datetime


class AlertUpdate(RequestModel):
    status: AlertStatus
