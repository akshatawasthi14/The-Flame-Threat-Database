from enum import StrEnum

class Role(StrEnum):
    REPORTER = "reporter"
    INVESTIGATOR = "investigator"
    ANALYST = "analyst"
    LEADER = "leader"
    ADMIN = "admin"

class ReportStatus(StrEnum):
    SUBMITTED = "submitted"
    ASSIGNED = "assigned"


class IncidentStatus(StrEnum):
    AWAITING_ANALYSIS = "awaiting_analysis"
    NEEDS_REASSESSMENT = "needs_reassessment"
    REVIEWED = "reviewed"


class ThreatLevel(StrEnum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class ReviewStatus(StrEnum):
    SUGGESTED = "suggested"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class LinkingStatus(StrEnum):
    PENDING = "pending"
    LINKED = "linked"
    UNKNOWN = "unknown"
    UNLINKED = "unlinked"


class Borough(StrEnum):
    MANHATTAN = "Manhattan"
    BROOKLYN = "Brooklyn"
    QUEENS = "Queens"
    BRONX = "Bronx"
    STATEN_ISLAND = "Staten Island"
