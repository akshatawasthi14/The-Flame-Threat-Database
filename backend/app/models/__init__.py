"""ORM classes that mirror scripts/sql/schema.sql (the source of truth for the database).
No relationship() attributes on purpose: lazy loading would bypass the clearance filter."""
from app.models.alert import Alert
from app.models.audit_log import AuditLog
from app.models.base import Base
from app.models.document_chunk import DocumentChunk
from app.models.incident import Incident
from app.models.link import IncidentVillain
from app.models.report import Report
from app.models.threat_assessment import ThreatAssessment
from app.models.user import User
from app.models.villain import Villain

__all__ = ["Alert", "AuditLog", "Base", "DocumentChunk", "Incident", "IncidentVillain",
           "Report", "ThreatAssessment", "User", "Villain"]
