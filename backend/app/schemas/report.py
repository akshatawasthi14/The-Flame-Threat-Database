from datetime import datetime

from pydantic import Field, model_validator

from app.enums import SourceType
from app.schemas.common import Clearance, DbId, RequestModel, ResponseModel, Text


class ReportCreate(RequestModel):
    incident_id: DbId | None = None
    villain_id: DbId | None = None
    content: Text = Field(min_length=10, max_length=20_000)
    source_type: SourceType
    reliability: float = Field(default=0.5, ge=0, le=1, allow_inf_nan=False)
    clearance: Clearance = 1

    @model_validator(mode="after")
    def needs_target(self):
        # a sighting may be recorded against a profile before any incident exists
        if self.incident_id is None and self.villain_id is None:
            raise ValueError("A report needs an incident_id or a villain_id")
        return self


class ReportOut(ResponseModel):
    id: int
    incident_id: int | None
    villain_id: int | None
    content: str
    source_type: str
    reliability: float
    clearance: int
    created_by: int | None
    created_at: datetime
