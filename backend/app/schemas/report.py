from datetime import datetime, timezone

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account: str = Field(min_length=1, max_length=20000)
    location: str | None = Field(default=None, max_length=250)
    observed_at: AwareDatetime | None = None

    @field_validator("account", "location")
    @classmethod
    def validate_text(cls, value, info):
        if value is None:
            return value
        if "\x00" in value:
            raise ValueError("Text cannot contain a null character.")
        if info.field_name == "account" and not value.strip():
            raise ValueError("Describe what you observed.")
        return value

    @field_validator("observed_at")
    @classmethod
    def normalize_time(cls, value):
        return value.astimezone(timezone.utc) if value else None

class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    reporter_id: int
    account: str
    location: str | None
    observed_at: datetime | None
    submitted_at: datetime
    status: str
