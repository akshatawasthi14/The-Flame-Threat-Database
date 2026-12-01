"""Allowed values. Kept free of framework imports so schemas, ML and tests share them.
The database enforces the same sets with CHECK constraints (scripts/sql/schema.sql)."""
from enum import StrEnum


class Role(StrEnum):
    ANALYST = "analyst"
    ADMIN = "admin"


class ThreatLevel(StrEnum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


THREAT_ORDER = [level.value for level in ThreatLevel]
THREAT_WEIGHT = {level: index + 1 for index, level in enumerate(THREAT_ORDER)}


class VillainStatus(StrEnum):
    ACTIVE = "active"
    DORMANT = "dormant"
    CAPTURED = "captured"
    DECEASED = "deceased"
    UNKNOWN = "unknown"


class SourceType(StrEnum):
    SIGHTING = "sighting"
    EYEWITNESS = "eyewitness"
    ARCHIVE = "archive"


class ReviewStatus(StrEnum):
    SUGGESTED = "suggested"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class LinkSource(StrEnum):
    MANUAL = "manual"
    ML = "ml"


class IncidentCategory(StrEnum):
    ENERGY_SURGE = "energy_surge"
    ASSAULT = "assault"
    SABOTAGE = "sabotage"
    THEFT = "theft"
    SIGHTING = "sighting"
    STRUCTURAL = "structural_damage"
    OTHER = "other"


class AbilityCategory(StrEnum):
    ELECTROMAGNETIC = "electromagnetic"
    ENERGY = "energy"
    PHYSICAL = "physical"
    PSIONIC = "psionic"
    TECHNOLOGICAL = "technological"
    ELEMENTAL = "elemental"
    UNKNOWN = "unknown"


class AlertType(StrEnum):
    REPEATED_LOCATION = "repeated_location"
    REPEATED_ABILITY = "repeated_ability"
    TIMING_CLUSTER = "timing_cluster"
    FREQUENCY_SPIKE = "frequency_spike"


class AlertStatus(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    DISMISSED = "dismissed"


class AuditAction(StrEnum):
    VIEW = "view"
    CREATE = "create"
    UPDATE = "update"
    APPROVE = "approve"
    REJECT = "reject"
    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    QUERY = "query"
