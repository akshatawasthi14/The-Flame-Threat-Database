from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import select

from app.auth.permissions import DatabaseSession, require_role
from app.enums import Role
from app.models.report import Report
from app.models.user import User
from app.schemas.report import ReportCreate, ReportResponse

router = APIRouter(prefix="/reports", tags=["Reports"])
Reporter = Annotated[User, Depends(require_role(Role.REPORTER))]

@router.post("", response_model=ReportResponse, status_code=201)
def submit_report(data: ReportCreate, reporter: Reporter, session: DatabaseSession):
    report = Report(reporter_id=reporter.id, **data.model_dump())
    session.add(report)
    session.commit()
    session.refresh(report)
    return report

@router.get("/me", response_model=list[ReportResponse])
def my_reports(reporter: Reporter, session: DatabaseSession):
    query = select(Report).where(Report.reporter_id == reporter.id).order_by(Report.id.desc())
    return session.scalars(query).all()

@router.get("/{report_id}", response_model=ReportResponse)
def report_detail(
    report_id: Annotated[int, Path(gt=0, le=2147483647)],
    reporter: Reporter,
    session: DatabaseSession,
):
    query = select(Report).where(Report.id == report_id, Report.reporter_id == reporter.id)
    report = session.scalar(query)
    if report is None:
        raise HTTPException(404, "Report not found.")
    return report
