import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.config import token_settings
from app.enums import Role
from app.models.incident import Incident
from app.models.report import Report
from app.models.user import User
from app.rag.assistant import find_matches
from app.rag.embeddings import EmbeddingError
from app.rag.llm import IncidentRanking
from app.rag.retriever import keyword_candidates, search_terms
from scripts.init_db import MIGRATIONS, migrate
from tests.test_reporter import api_client, test_database

PASSWORD = "Fictional test password"


class InvestigatorWorkflowTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"JWT_SECRET": "x" * 48, "JWT_TTL_MINUTES": "60", "GEMINI_API_KEY": "",
                                      "GROQ_API_KEY": "fixture-key", "GROQ_MODEL": "openai/gpt-oss-20b"})
        env.start()
        self.addCleanup(env.stop)
        token_settings.cache_clear()
        self.addCleanup(token_settings.cache_clear)

    def test_shortlist_scores_small_archive_and_limits_model_context(self):
        now = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
        with test_database() as engine:
            if engine.dialect.name == "postgresql":
                migrate(engine)
            with Session(engine) as session:
                staff = User(username="shortlist_staff", password_hash="unused", role=Role.INVESTIGATOR.value)
                session.add(staff)
                session.flush()
                old = Incident(summary="EMP and ice", description="Observed gas", location="Queens",
                               observed_at=now - timedelta(days=2), created_by=staff.id)
                context = Incident(summary="Flickering lights", location="  BROOKLYN ", observed_at=now,
                                   created_by=staff.id)
                place_only = Incident(summary="Unexplained event", location="Brooklyn", created_by=staff.id)
                time_only = Incident(summary="Light faded", location="Queens", observed_at=now,
                                     created_by=staff.id)
                report = Report(account="The EMP released ice and gas", location="Brooklyn", observed_at=now,
                                reporter_id=staff.id)
                session.add_all([old, context, place_only, time_only, report])
                session.flush()
                self.assertEqual(search_terms(report.account), ["emp", "released", "ice", "gas"])
                small, scores = keyword_candidates(session, report.account, report.location, now)
                self.assertEqual([row.id for row in small], [old.id, context.id, time_only.id, place_only.id])
                self.assertEqual(scores[old.id], 1.0)
                self.assertAlmostEqual(scores[context.id], 0.0)

                for i in range(30):
                    session.add(Incident(summary=f"Unrelated record {i}", created_by=staff.id))
                session.commit()
                pool, _ = keyword_candidates(session, report.account, report.location, now)
                self.assertEqual(len({row.id for row in pool}), 24)
                self.assertIn(old.id, [row.id for row in pool])
                self.assertIn(context.id, [row.id for row in pool])
                with patch("app.rag.assistant.rank_incidents", return_value=IncidentRanking(matches=[])) as ranker:
                    result = find_matches(session, report, 5)
                sent_ids = [row["incident_id"] for row in json.loads(ranker.call_args.args[2])["candidates"]]
                self.assertEqual(result.candidate_count, 24)
                self.assertEqual(len(sent_ids), 10)
                self.assertEqual(sent_ids[0], context.id)
                self.assertIn(old.id, sent_ids)

    def sign_in(self, client, username):
        response = client.post("/auth/login", json={"username": username, "password": PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    def submit(self, client, reporter, account):
        response = client.post("/reports", headers=reporter, json={
            "account": account, "location": "Baxter Building", "observed_at": "2026-12-01T20:00:00+05:30",
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def test_workflow_and_candidate_validation(self):
        with test_database() as engine:
            if engine.dialect.name == "postgresql":
                self.assertEqual(migrate(engine), [path.name for path in sorted(MIGRATIONS.glob("*.sql"))])
                self.assertEqual(migrate(engine), [])
            with Session(engine) as session:
                session.add(User(username="investigator", role=Role.INVESTIGATOR.value,
                                 password_hash=hash_password(PASSWORD)))
                session.commit()

            with api_client(engine) as client, patch("app.rag.assistant.rank_incidents") as ranker:
                registration = client.post("/auth/register", json={"username": "witness", "password": PASSWORD})
                self.assertEqual(registration.status_code, 201)
                reporter = self.sign_in(client, "witness")
                staff = self.sign_in(client, "investigator")
                base = "/investigator/reports"
                first_id = self.submit(client, reporter, "  The lights went out.  ")
                first = f"{base}/{first_id}"
                self.assertEqual(client.get(base).status_code, 401)
                self.assertEqual(client.get(base, headers=reporter).status_code, 403)
                self.assertEqual(client.post(first + "/matches", headers=reporter).status_code, 403)
                self.assertEqual(client.post(first + "/incident", headers=reporter,
                                             json={"summary": "Forbidden"}).status_code, 403)
                self.assertEqual(client.get(first, headers=staff).json()["account"], "  The lights went out.  ")
                self.assertEqual(client.post(first + "/matches", headers=staff).json()["matches"], [])
                ranker.assert_not_called()

                with patch("app.rag.embeddings.generate_embedding", side_effect=EmbeddingError(504, "Test timeout")):
                    created = client.post(first + "/incident", headers=staff, json={
                        "summary": "Power outage.", "description": "The east wing lost power.",
                    })
                self.assertEqual(created.status_code, 201, created.text)
                incident = created.json()
                self.assertEqual(incident["observed_at"][:16], "2026-12-01T14:30")
                self.assertEqual(incident["location"], "Baxter Building")
                first_incident_id = incident["id"]
                second_id = self.submit(client, reporter, "Screens flickered in a brief voltage spike.")
                another = client.post(f"{base}/{second_id}/incident", headers=staff, json={
                    "summary": "Earlier electrical disturbance.", "observed_at": "2026-11-01T10:15:00Z",
                })
                self.assertEqual(another.status_code, 201)
                other_incident_id = another.json()["id"]
                new_id = self.submit(client, reporter, "Power went out at 8 PM. Email witness@example.test.")
                new = f"{base}/{new_id}"
                self.assertEqual([row["id"] for row in client.get(base, headers=staff).json()], [new_id])

                ranker.return_value = IncidentRanking(matches=[
                    {"incident_id": 123456789, "relevance": "high", "match_type": "related_incident", "reason": "Fake"},
                    {"incident_id": first_incident_id, "relevance": "high",
                     "match_type": "possible_same_incident", "reason": "Same location and outage."},
                    {"incident_id": other_incident_id, "relevance": "medium",
                     "match_type": "related_incident", "reason": "Similar electrical effects on a different date."},
                    {"incident_id": first_incident_id, "relevance": "low",
                     "match_type": "related_incident", "reason": "Repeated ID"},
                ])
                result = client.post(new + "/matches", headers=staff)
                self.assertEqual(result.status_code, 200, result.text)
                matches = result.json()["matches"]
                self.assertEqual([row["incident_id"] for row in matches], [first_incident_id, other_incident_id])
                self.assertEqual(matches[0]["match_type"], "possible_same_incident")
                self.assertEqual(matches[1]["match_type"], "related_incident")
                self.assertEqual(matches[0]["summary"], "Power outage.")
                self.assertEqual(matches[0]["description"], "The east wing lost power.")
                payload = ranker.call_args.args[2]
                self.assertNotIn("witness@example.test", payload)
                self.assertNotIn("reporter_id", payload)
                self.assertEqual(len(json.loads(payload)["candidates"]), 2)
                self.assertEqual(client.post(new + "/matches", headers=staff).json(), result.json())
                self.assertEqual(ranker.call_count, 2)
                self.assertIsNone(client.get(new, headers=staff).json()["incident_id"])

                with Session(engine) as session:
                    session.get(Incident, first_incident_id).summary = "Power outage near the entrance."
                    session.commit()
                ranker.return_value = IncidentRanking(matches=[])
                self.assertEqual(client.post(new + "/matches", headers=staff).json()["matches"], [])
                self.assertEqual(ranker.call_count, 3)

                attached = client.put(new + "/incident", headers=staff, json={"incident_id": first_incident_id})
                self.assertEqual(attached.status_code, 200, attached.text)
                self.assertEqual([row["id"] for row in attached.json()["reports"]], [first_id, new_id])
                self.assertEqual(client.put(new + "/incident", headers=staff,
                                            json={"incident_id": first_incident_id}).json(), attached.json())
                self.assertEqual(client.put(new + "/incident", headers=staff,
                                            json={"incident_id": other_incident_id}).status_code, 409)
                self.assertEqual(client.post(new + "/incident", headers=staff,
                                             json={"summary": "Duplicate incident"}).status_code, 409)
                self.assertEqual(client.get(base, headers=staff).json(), [])
                self.assertEqual(client.get(f"/reports/{new_id}", headers=reporter).json()["status"], "assigned")
                restored = client.get(f"/investigator/incidents/{first_incident_id}", headers=staff)
                self.assertEqual(restored.json()["reports"][0]["account"], "  The lights went out.  ")

                unassigned_a = self.submit(client, reporter, "First witness to a separate event.")
                unassigned_b = self.submit(client, reporter, "Second witness to the same event.")
                group_url = f"{base}/{unassigned_a}/incident"
                rejected = client.post(group_url, headers=staff, json={
                    "summary": "Invalid grouping", "additional_report_ids": [first_id, unassigned_b],
                })
                self.assertEqual(rejected.status_code, 409)
                self.assertIsNone(client.get(f"{base}/{unassigned_b}", headers=staff).json()["incident_id"])
                grouped = client.post(group_url, headers=staff, json={
                    "summary": "Reviewed accounts from a separate event.", "additional_report_ids": [unassigned_b],
                })
                self.assertEqual(grouped.status_code, 201)
                self.assertEqual([item["id"] for item in grouped.json()["reports"]], [unassigned_a, unassigned_b])

    @unittest.skipUnless(os.getenv("FLAME_TEST_POSTGRES") == "1", "requires PostgreSQL")
    def test_upgrade_preserves_a_phase_one_report_and_searches_old_incidents(self):
        with test_database() as engine:
            with tempfile.TemporaryDirectory() as directory:
                shutil.copy(MIGRATIONS / "001_reporter.sql", directory)
                with patch("scripts.init_db.MIGRATIONS", Path(directory)):
                    self.assertEqual(migrate(engine), ["001_reporter.sql"])

            with engine.begin() as conn:
                owner = conn.exec_driver_sql(
                    "INSERT INTO users (username, password_hash) VALUES (%s, %s) RETURNING id",
                    ("original_witness", hash_password(PASSWORD)),
                ).scalar_one()
                report_id = conn.exec_driver_sql(
                    "INSERT INTO reports (reporter_id, account) VALUES (%s, %s) RETURNING id",
                    (owner, "  A transformer burst outside.  "),
                ).scalar_one()
            self.assertEqual(migrate(engine), [path.name for path in sorted(MIGRATIONS.glob("*.sql"))][1:])
            self.assertEqual(migrate(engine), [])

            with Session(engine) as session:
                investigator = User(username="investigator", role="investigator", password_hash=hash_password(PASSWORD))
                session.add(investigator)
                session.flush()
                old = Incident(summary="The transformer burst in the street.", created_by=investigator.id)
                session.add(old)
                session.flush()
                old_id = old.id
                session.execute(insert(Incident), [
                    {"summary": f"Unrelated construction incident {i}", "created_by": investigator.id}
                    for i in range(26)
                ])
                session.commit()

            with api_client(engine) as client, patch("app.rag.assistant.rank_incidents") as ranker:
                ranker.return_value = IncidentRanking(matches=[])
                staff = self.sign_in(client, "investigator")
                reporter = self.sign_in(client, "original_witness")
                path = f"/investigator/reports/{report_id}"
                self.assertEqual(client.get(f"/reports/{report_id}", headers=reporter).json()["account"],
                                 "  A transformer burst outside.  ")
                matches = client.post(path + "/matches", headers=staff)
                self.assertEqual(matches.status_code, 200)
                self.assertEqual(matches.json()["candidate_count"], 24)
                shortlist = json.loads(ranker.call_args.args[2])["candidates"]
                self.assertEqual(len(shortlist), 10)
                self.assertIn(old_id, {candidate["incident_id"] for candidate in shortlist})
                self.assertEqual(client.put(path + "/incident", headers=staff,
                                            json={"incident_id": old_id}).status_code, 200)
