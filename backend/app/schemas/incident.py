from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.enums import AbilityCategory, IncidentCategory, ThreatLevel
from app.schemas.common import (Clearance, DbId, EventTime, Latitude, Longitude, RequestModel,
                                ResponseModel, Text, clean_list, reject_nulls)


class _Tags(RequestModel):
    @field_validator("ability_tags", check_fields=False)
    @classmethod
    def tidy(cls, value):
        return None if value is None else clean_list(value, lower=True)


class IncidentCreate(_Tags):
    title: Text = Field(min_length=1, max_length=200)
    description: Text = Field(default="", max_length=10_000)
    event_time: EventTime
    location: Text | None = Field(default=None, max_length=200)
    lat: Latitude | None = None
    lng: Longitude | None = None
    category: IncidentCategory = IncidentCategory.OTHER
    ability_category: AbilityCategory = AbilityCategory.UNKNOWN
    ability_tags: list[Text] = Field(default_factory=list, max_length=20)
    impact_level: int | None = Field(default=None, ge=1, le=10)
    energy_intensity: float | None = Field(default=None, ge=0, le=1000, allow_inf_nan=False)
    threat_level: ThreatLevel | None = None
    threat_reason: Text | None = Field(default=None, max_length=2000)
    clearance: Clearance = 1

    @model_validator(mode="after")
    def consistent(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be given together")
        if self.threat_level and not self.threat_reason:
            raise ValueError("threat_reason is required with threat_level")
        return self


class IncidentUpdate(_Tags):
    title: Text | None = Field(default=None, min_length=1, max_length=200)
    description: Text | None = Field(default=None, max_length=10_000)
    event_time: EventTime | None = None
    location: Text | None = Field(default=None, max_length=200)
    lat: Latitude | None = None
    lng: Longitude | None = None
    category: IncidentCategory | None = None
    ability_category: AbilityCategory | None = None
    ability_tags: list[Text] | None = Field(default=None, max_length=20)
    impact_level: int | None = Field(default=None, ge=1, le=10)
    energy_intensity: float | None = Field(default=None, ge=0, le=1000, allow_inf_nan=False)
    threat_level: ThreatLevel | None = None
    threat_reason: Text | None = Field(default=None, max_length=2000)
    clearance: Clearance | None = None

    @model_validator(mode="after")
    def consistent(self):
        reject_nulls(self, ("title", "description", "event_time", "category", "ability_category",
                            "ability_tags", "clearance"))
        sent = self.model_fields_set
        if ("lat" in sent) != ("lng" in sent) or (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be changed together")
        if self.threat_level and not self.threat_reason:
            raise ValueError("threat_reason is required when changing threat_level")
        return self


class ManualLinkRequest(RequestModel):
    villain_id: DbId
    evidence_report_ids: list[DbId] = Field(default_factory=list, max_length=50)


class IncidentOut(ResponseModel):
    id: int
    title: str
    description: str
    event_time: datetime
    location: str | None
    lat: float | None
    lng: float | None
    category: str
    ability_category: str
    ability_tags: list[str]
    impact_level: int | None
    energy_intensity: float | None
    threat_level: str | None
    threat_reason: str | None
    clearance: int
    created_at: datetime
    updated_at: datetime
