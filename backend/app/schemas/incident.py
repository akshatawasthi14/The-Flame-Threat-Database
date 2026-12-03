from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.enums import Borough
from app.schemas.report import ReportResponse

RecordId = Annotated[int, Field(gt=0, le=2147483647)]


class IncidentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=20000)
    description: str | None = Field(default=None, max_length=20000)
    location: str | None = Field(default=None, max_length=250)
    observed_at: AwareDatetime | None = None
    additional_report_ids: list[RecordId] = Field(default_factory=list, max_length=25)
    borough: Borough | None = None
    latitude: float | None = Field(default=None, ge=40.45, le=40.95)
    longitude: float | None = Field(default=None, ge=-74.27, le=-73.68)

    @model_validator(mode="after")
    def paired_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Provide both latitude and longitude, or leave both blank.")
        return self

    @field_validator("summary", "description", "location")
    @classmethod
    def validate_text(cls, value, info):
        if value is not None and ("\x00" in value or (info.field_name == "summary" and not value.strip())):
            raise ValueError("Provide valid incident text.")
        return value

    @field_validator("observed_at")
    @classmethod
    def normalize_time(cls, value):
        return value.astimezone(timezone.utc) if value else None


class IncidentAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: RecordId


class InvestigatorReport(ReportResponse):
    incident_id: int | None


class IncidentDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    summary: str
    description: str | None
    location: str | None
    observed_at: datetime | None
    created_by: int
    created_at: datetime
    status: str
    borough: Borough | None
    latitude: float | None
    longitude: float | None
    reports: list[InvestigatorReport]


class Match(BaseModel):
    incident_id: int
    relevance: Literal["high", "medium", "low"]
    match_type: Literal["possible_same_incident", "related_incident"]
    reason: str
    summary: str
    description: str | None
    location: str | None
    observed_at: datetime | None
    status: str


class ReportMatches(BaseModel):
    report_id: int
    candidate_count: int
    matches: list[Match]
