from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.enums import ThreatLevel, VillainStatus
from app.schemas.common import (Latitude, Longitude, RequestModel, ResponseModel, Text, clean_list,
                                reject_nulls)


class _Lists(RequestModel):
    @field_validator("aliases", "affiliations", check_fields=False)
    @classmethod
    def tidy(cls, value):
        return None if value is None else clean_list(value)

    @field_validator("abilities", check_fields=False)
    @classmethod
    def tidy_lower(cls, value):
        # stored lower-case, so the ability filter is case-insensitive
        return None if value is None else clean_list(value, lower=True)


class VillainCreate(_Lists):
    name: Text = Field(min_length=1, max_length=120)
    aliases: list[Text] = Field(default_factory=list, max_length=30)
    abilities: list[Text] = Field(default_factory=list, max_length=50)
    affiliations: list[Text] = Field(default_factory=list, max_length=30)
    last_location: Text | None = Field(default=None, max_length=200)
    last_lat: Latitude | None = None
    last_lng: Longitude | None = None
    status: VillainStatus = VillainStatus.UNKNOWN
    threat_level: ThreatLevel | None = None
    threat_reason: Text | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def consistent(self):
        if (self.last_lat is None) != (self.last_lng is None):
            raise ValueError("last_lat and last_lng must be given together")
        if self.threat_level and not self.threat_reason:
            raise ValueError("threat_reason is required with threat_level")
        return self


class VillainUpdate(_Lists):
    name: Text | None = Field(default=None, min_length=1, max_length=120)
    aliases: list[Text] | None = Field(default=None, max_length=30)
    abilities: list[Text] | None = Field(default=None, max_length=50)
    affiliations: list[Text] | None = Field(default=None, max_length=30)
    last_location: Text | None = Field(default=None, max_length=200)
    last_lat: Latitude | None = None
    last_lng: Longitude | None = None
    status: VillainStatus | None = None
    threat_level: ThreatLevel | None = None
    threat_reason: Text | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def consistent(self):
        reject_nulls(self, ("name", "aliases", "abilities", "affiliations", "status"))
        sent = self.model_fields_set
        if ("last_lat" in sent) != ("last_lng" in sent) or (self.last_lat is None) != (self.last_lng is None):
            raise ValueError("last_lat and last_lng must be changed together")
        # changing a classification means saying why, even if an older reason exists
        if self.threat_level and not self.threat_reason:
            raise ValueError("threat_reason is required when changing threat_level")
        return self


class VillainOut(ResponseModel):
    id: int
    name: str
    aliases: list[str]
    abilities: list[str]
    affiliations: list[str]
    last_location: str | None
    last_lat: float | None
    last_lng: float | None
    status: str
    threat_level: str | None
    threat_reason: str | None
    created_at: datetime
    updated_at: datetime


class HistoryEntry(ResponseModel):
    incident_id: int
    title: str
    event_time: datetime
    threat_level: str | None
    link_status: str


class VillainProfile(VillainOut):
    history: list[HistoryEntry]
