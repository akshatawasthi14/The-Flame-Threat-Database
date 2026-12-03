"""Measure investigator retrieval using fictional reports with known incident IDs."""
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.user import User
from app.rag.reranker import INVESTIGATOR_WEIGHTS, rerank_incidents
from app.rag.retriever import keyword_candidates
from scripts.init_db import migrate
from tests.test_reporter import test_database

DATA = Path(__file__).resolve().parents[2] / "data"


def records(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def observed(record):
    value = record.get("observed_at")
    return datetime.fromisoformat(value) if value else None


def evaluate(session, original_retriever=None):
    staff = User(username="retrieval_evaluation", role="investigator", password_hash="unused")
    session.add(staff)
    session.flush()
    incident_ids = {}
    for row in records("incidents.json"):
        case = Incident(summary=row["summary"], description=row["description"], location=row["location"],
                        observed_at=observed(row), created_by=staff.id)
        session.add(case)
        session.flush()
        incident_ids[row["key"]] = case.id

    rankings = {"initial_24": [], "reranked_10": []}
    if original_retriever is not None:
        rankings["previous_24"] = []
        rankings["previous_first_10"] = []
    for report in records("reports.json"):
        location, time = report["location"], observed(report)
        target = incident_ids[report["incident_key"]]
        pool, scores = keyword_candidates(session, report["account"], location, time)
        ranked = rerank_incidents(pool, scores, location, time, INVESTIGATOR_WEIGHTS)
        results = {"initial_24": pool, "reranked_10": ranked}
        if original_retriever is not None:
            previous = original_retriever(session, report["account"], location, time)
            results.update(previous_24=previous, previous_first_10=previous[:10])
        for label, candidates in results.items():
            rank = next((index for index, case in enumerate(candidates, start=1) if case.id == target), None)
            rankings[label].append(rank)

    metrics = {}
    for label, ranks in rankings.items():
        hits = [rank for rank in ranks if rank is not None]
        metrics[label] = {
            "queries": len(ranks),
            "recall": round(len(hits) / len(ranks), 4),
            "mrr": round(sum(1 / rank for rank in hits) / len(ranks), 4),
        }
    return metrics


if __name__ == "__main__":
    with test_database() as engine, Session(engine) as session:
        if engine.dialect.name == "postgresql":
            migrate(engine)
        print(json.dumps(evaluate(session), indent=2))
