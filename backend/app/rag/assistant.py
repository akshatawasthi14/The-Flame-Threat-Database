import hashlib
import json
import os
import re
from collections import OrderedDict
from threading import Lock
from time import monotonic

from dotenv import load_dotenv
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import ENV_FILE
from app.models.report import Report
from app.rag.llm import RankedIncident, rank_incidents
from app.rag.retriever import candidates_for_report
from app.schemas.incident import Match, ReportMatches

CACHE_TTL_SECONDS = 600
CACHE_LIMIT = 128
_cache: OrderedDict[str, tuple[float, tuple[RankedIncident, ...]]] = OrderedDict()
_cache_lock = Lock()
_contact = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\w)")


def cloud_text(value: str | None, max_chars: int) -> str | None:
    if value is None:
        return None
    return " ".join(_contact.sub("[contact removed]", value).split())[:max_chars]


def find_matches(session: Session, report: Report, limit: int) -> ReportMatches:
    candidates = candidates_for_report(session, report)
    if not candidates:
        return ReportMatches(report_id=report.id, candidate_count=0, matches=[])

    load_dotenv(ENV_FILE)
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-20b"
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
    key = hashlib.sha256(f"{model}:{report.id}:{payload}".encode()).hexdigest()
    # Keep loaded values and return the database connection before cloud I/O.
    session.expunge_all()
    session.rollback()
    with _cache_lock:
        cached = _cache.get(key)
        if cached and cached[0] > monotonic():
            _cache.move_to_end(key)
            ranking = cached[1]
        else:
            ranking = None
    if ranking is None:
        seen = set()
        valid = []
        for item in rank_incidents(model, api_key, payload).matches:
            reason = item.reason.strip()
            if item.incident_id in by_id and item.incident_id not in seen and reason:
                seen.add(item.incident_id)
                valid.append(item.model_copy(update={"reason": reason[:500]}))
        ranking = tuple(valid)
        with _cache_lock:
            _cache[key] = (monotonic() + CACHE_TTL_SECONDS, ranking)
            _cache.move_to_end(key)
            if len(_cache) > CACHE_LIMIT:
                _cache.popitem(last=False)

    return ReportMatches(
        report_id=report.id,
        candidate_count=len(candidates),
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
