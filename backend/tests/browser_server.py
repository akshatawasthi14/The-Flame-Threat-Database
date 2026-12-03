"""Run the browser test API on loopback with controlled Gemini and Groq responses."""
import json
import os
import sys
from datetime import datetime, timezone
from threading import Thread

import uvicorn
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.database import get_session
from app.main import create_app
from app.models.incident import Incident
from app.models.link import IncidentVillain
from app.models.report import Report
from app.models.user import User
from app.models.villain import Villain
from app.rag import assistant, embeddings, linking
from app.rag.linking import LinkingRanking
from app.rag.llm import IncidentRanking
from scripts.backfill_embeddings import backfill
from scripts.init_db import migrate
from tests.test_reporter import test_database

PASSWORD = "Browser test password only"
EMBEDDING_MODEL = "gemini-embedding-2"


def test_embedding(_model, _key, _text):
    return [1.0] + [0.0] * (embeddings.DIMENSIONS - 1)


def fixture(engine):
    with Session(engine) as db:
        users = [User(username=role + "_test", role=role, password_hash=hash_password(PASSWORD))
                 for role in ("investigator", "analyst", "admin")]
        villain = Villain(name="Flux Test Warden", aliases=[], abilities=["Electrical interference"], affiliations=[],
                          characteristics="Fictional browser test dossier.", status="active")
        db.add_all([*users, villain])
        db.flush()
        archived = Incident(
            summary="Archived corridor disruption", created_by=users[0].id, status="reviewed", borough="Brooklyn",
            location="Brooklyn", observed_at=datetime(2026, 11, 29, 18, tzinfo=timezone.utc),
            threat_level="Medium", reviewed_revision=1, linking_status="linked", link_reviewed_revision=1,
        )
        db.add(archived)
        db.flush()
        report = Report(account="An archived witness saw the lights pulse.", reporter_id=users[0].id,
                        incident_id=archived.id, status="assigned")
        db.add(report)
        db.flush()
        db.add(IncidentVillain(
            incident_id=archived.id, villain_id=villain.id, evidence_revision=1, status="confirmed",
            source="synthetic", reason="Test archive association", evidence_incident_ids=[],
            evidence_report_ids=[report.id],
        ))
        db.commit()
        if engine.dialect.name == "postgresql":
            backfill(db, EMBEDDING_MODEL, "test-double-only")


def compare_report(_model, _key, payload):
    record = json.loads(payload)
    matches = [
        {"incident_id": row["incident_id"], "relevance": "high", "match_type": "possible_same_incident",
         "reason": "Both witnesses describe the same east wing outage."}
        for row in record["candidates"] if "East wing" in row["summary"]
    ]
    return IncidentRanking(matches=matches)


def compare_links(_model, _key, payload):
    record = json.loads(payload)
    return LinkingRanking(
        related_incidents=[
            {"incident_id": item["incident_id"], "relevance": "high", "match_type": "related_incident",
             "reason": "Similar electrical observations."}
            for item in record["historical_incidents"] if item["summary"].startswith("Archived corridor")
        ],
        villains=[
            {"villain_id": villain["villain_id"], "reason": "Matches the recorded electrical ability."}
            for villain in record["villain_dossiers"] if villain["name"] == "Flux Test Warden"
        ],
    )


if __name__ == "__main__":
    port = int(os.getenv("FLAME_BROWSER_PORT", "8011"))
    origin = os.getenv("FLAME_BROWSER_ORIGIN", "http://127.0.0.1:5179")
    os.environ["APP_ENV"] = "development"
    os.environ["JWT_SECRET"] = os.urandom(32).hex()
    os.environ["GROQ_API_KEY"] = "test-double-only"
    os.environ["GEMINI_API_KEY"] = "test-double-only"
    os.environ["GEMINI_EMBEDDING_MODEL"] = EMBEDDING_MODEL
    os.environ["FRONTEND_ORIGINS"] = origin
    assistant.rank_incidents = compare_report
    embeddings.generate_embedding = test_embedding
    linking.generate_embedding = test_embedding
    linking.rank_links = compare_links
    with test_database(single_connection=True) as engine:
        if engine.dialect.name == "postgresql":
            migrate(engine)
        fixture(engine)
        app = create_app()

        def session_override():
            with Session(engine) as db:
                yield db

        app.dependency_overrides[get_session] = session_override
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port))
        if os.getenv("FLAME_BROWSER_CLOSE_ON_STDIN") == "1":
            def close_on_eof():
                sys.stdin.buffer.read(1)
                server.should_exit = True
            Thread(target=close_on_eof, daemon=True).start()
        server.run()
