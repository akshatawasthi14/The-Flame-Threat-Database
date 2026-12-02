"""Load the fictional analyst dossiers and archived case files."""
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_urlsafe

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.database import get_engine
from app.enums import IncidentStatus, LinkingStatus, ReportStatus, ReviewStatus, Role
from app.models.incident import Incident
from app.models.link import IncidentVillain
from app.models.report import Report
from app.models.user import User
from app.models.villain import Villain

DATA = Path(__file__).resolve().parents[2] / "data"
ARCHIVE_USER = "synthetic_archive"


def read(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def fixture_time(value):
    return datetime.fromisoformat(value) if value else None


def seed(session: Session):
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(24011702)"))
    owner = session.scalar(select(User).where(User.username == ARCHIVE_USER))
    if owner is None:
        owner = User(username=ARCHIVE_USER, role=Role.INVESTIGATOR.value,
                     password_hash=hash_password(token_urlsafe(48)))
        session.add(owner)
        session.flush()

    existing_villains = {item.name: item for item in session.scalars(select(Villain))}
    profiles = {}
    for row in read("villains"):
        villain = existing_villains.get(row["name"])
        if villain is None:
            villain = Villain(**{name: value for name, value in row.items() if name != "key"})
            session.add(villain)
        profiles[row["key"]] = villain

    existing_incidents = {item.summary: item for item in session.scalars(
        select(Incident).where(Incident.created_by == owner.id)
    )}
    cases = {}
    links = []
    for row in read("incidents"):
        incident = existing_incidents.get(row["summary"])
        if incident is None:
            incident = Incident(summary=row["summary"], description=row["description"], location=row["location"],
                                observed_at=fixture_time(row["observed_at"]), created_by=owner.id,
                                status=IncidentStatus.REVIEWED.value, reviewed_revision=1,
                                link_reviewed_revision=1, linking_status=(
                                    LinkingStatus.LINKED.value if row["confirmed_villain_key"] else LinkingStatus.UNKNOWN.value
                                ), link_review_reason="Simulated archival review.",
                                threat_level=row["threat_level"])
            session.add(incident)
        cases[row["key"]] = incident
        if row["confirmed_villain_key"]:
            links.append((row["key"], row["confirmed_villain_key"]))
    session.flush()

    case_ids = [item.id for item in cases.values()]
    existing_reports = {
        (item.incident_id, item.account): item for item in session.scalars(
            select(Report).where(Report.reporter_id == owner.id, Report.incident_id.in_(case_ids))
        )
    }
    all_reports = defaultdict(list)
    for row in read("reports"):
        incident_id = cases[row["incident_key"]].id
        report = existing_reports.get((incident_id, row["account"]))
        if report is None:
            report = Report(reporter_id=owner.id, incident_id=incident_id,
                            account=row["account"], location=row["location"],
                            observed_at=fixture_time(row["observed_at"]), status=ReportStatus.ASSIGNED.value)
            session.add(report)
        all_reports[row["incident_key"]].append(report)
    session.flush()
    known_links = {
        (incident_id, villain_id)
        for incident_id, villain_id in session.execute(
            select(IncidentVillain.incident_id, IncidentVillain.villain_id)
            .where(IncidentVillain.incident_id.in_(case_ids))
        )
    }
    for case_key, villain_key in links:
        case, villain = cases[case_key], profiles[villain_key]
        if (case.id, villain.id) not in known_links:
            session.add(IncidentVillain(
                incident_id=case.id, villain_id=villain.id, evidence_revision=1,
                status=ReviewStatus.CONFIRMED.value, source="synthetic",
                reason="Confirmed association supplied by the fictional archive.",
                evidence_incident_ids=[], evidence_report_ids=[item.id for item in all_reports[case_key]],
                reviewed_by=owner.id, reviewed_at=datetime.now(timezone.utc),
                review_reason="Synthetic archival ground truth.",
            ))
    session.commit()


if __name__ == "__main__":
    with Session(get_engine()) as session:
        seed(session)
    print("The fictional profiles, archived incidents, reports, and confirmed links are ready.")
