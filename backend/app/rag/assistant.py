import json

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import groq_settings
from app.models.report import Report
from app.rag.llm import rank_incidents
from app.rag.reranker import INVESTIGATOR_WEIGHTS, rerank_incidents
from app.rag.retriever import keyword_candidates
from app.rag.text import cloud_text
from app.schemas.incident import Match, ReportMatches


def find_matches(session: Session, report: Report, limit: int) -> ReportMatches:
    candidates, scores = keyword_candidates(session, report.account, report.location, report.observed_at)
    if not candidates:
        return ReportMatches(report_id=report.id, candidate_count=0, matches=[])
    candidate_count = len(candidates)
    candidates = rerank_incidents(candidates, scores, report.location, report.observed_at, INVESTIGATOR_WEIGHTS)

    model, api_key = groq_settings()
    if not api_key:
        raise HTTPException(503, "Similarity search needs GROQ_API_KEY. You can still create or attach an incident.")

    by_id = {incident.id: incident for incident in candidates}
    payload = json.dumps({
        "report": {
            "account": cloud_text(report.account, 2400),
            "location": cloud_text(report.location, 160),
            "observed_at": report.observed_at,
        },
        "candidates": [
            {
                "incident_id": item.id,
                "summary": cloud_text(item.summary, 550),
                "description": cloud_text(item.description, 450),
                "location": cloud_text(item.location, 160),
                "observed_at": item.observed_at,
            }
            for item in candidates
        ],
    }, default=str, ensure_ascii=False)
    report_id = report.id
    # Keep loaded values and return the database connection before cloud I/O.
    session.expunge_all()
    session.rollback()
    ranking = []
    seen = set()
    for item in rank_incidents(model, api_key, payload).matches:
        reason = item.reason.strip()
        if item.incident_id in by_id and item.incident_id not in seen and reason:
            seen.add(item.incident_id)
            ranking.append(item.model_copy(update={"reason": reason[:500]}))

    return ReportMatches(
        report_id=report_id,
        candidate_count=candidate_count,
        matches=[
            Match(
                **item.model_dump(),
                summary=by_id[item.incident_id].summary,
                description=by_id[item.incident_id].description,
                location=by_id[item.incident_id].location,
                observed_at=by_id[item.incident_id].observed_at,
                status=by_id[item.incident_id].status,
            )
            for item in ranking[:limit]
        ],
    )
