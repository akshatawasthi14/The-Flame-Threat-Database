import os
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.config import token_settings
from app.enums import ReviewStatus, Role
from app.models.incident import Incident
from app.models.link import IncidentVillain
from app.models.report import Report
from app.models.user import User
from app.models.villain import Villain
from app.rag.linking import LinkingRanking
from scripts.init_db import MIGRATIONS, migrate
from scripts.seed_db import seed
from tests.test_reporter import api_client, test_database

PASSWORD = "Fictional staff password"
LEVELS = {"Low", "Medium", "High", "Critical"}


def ranking(incident_id, villain_id, history):
    return LinkingRanking(
        related_incidents=[
            {"incident_id": 999999, "relevance": "high", "match_type": "related_incident", "reason": "Fabricated"},
            {"incident_id": incident_id, "relevance": "high", "match_type": "related_incident", "reason": "Self"},
            *({"incident_id": item, "relevance": "high", "match_type": "related_incident",
               "reason": "Comparable electromagnetic disturbance."} for item in history),
        ],
        villains=[{"villain_id": villain_id, "reason": "Compatible electrical observations."},
                  {"villain_id": 999999, "reason": "Fabricated"}],
    )


class AnalystWorkflowTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"JWT_SECRET": "x" * 48, "GROQ_API_KEY": "mock-only"})
        env.start()
        self.addCleanup(env.stop)
        token_settings.cache_clear()
        self.addCleanup(token_settings.cache_clear)

    def sign_in(self, client, username):
        response = client.post("/auth/login", json={"username": username, "password": PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    def test_seed_is_repeatable(self):
        with test_database() as engine:
            if engine.dialect.name == "postgresql":
                migrate(engine)
            with Session(engine) as session:
                for _ in range(2):
                    seed(session)
                    counts = [session.scalar(select(func.count()).select_from(model))
                              for model in (Villain, Incident, Report, IncidentVillain)]
                    self.assertEqual(counts, [24, 192, 288, 120])

    def test_workflow_and_stale_evidence(self):
        with test_database() as engine:
            if engine.dialect.name == "postgresql":
                self.assertEqual(migrate(engine), [path.name for path in sorted(MIGRATIONS.glob("*.sql"))])
            with Session(engine) as session:
                staff = User(username="investigator", role=Role.INVESTIGATOR.value, password_hash=hash_password(PASSWORD))
                analyst = User(username="analyst", role=Role.ANALYST.value, password_hash=hash_password(PASSWORD))
                a = Villain(name="Flux Warden", aliases=[], abilities=["electromagnetic disruption"], affiliations=[],
                            characteristics="A repeating magnetic signature.", status="active")
                b = Villain(name="False Lead", aliases=[], abilities=["light"], affiliations=[],
                            characteristics="Unconfirmed dossier.", status="unknown")
                session.add_all([staff, analyst, a, b])
                session.flush()
                villain_id, excluded_villain = a.id, b.id
                cases = [Incident(summary=f"Archived outage {i}", created_by=staff.id,
                                  linking_status="linked" if i < 3 else "pending",
                                  link_reviewed_revision=1 if i < 3 else None,
                                  observed_at=datetime.fromisoformat("2026-11-30T12:00:00+00:00"))
                         for i in range(4)]
                session.add_all(cases)
                session.flush()
                history = [item.id for item in cases]
                for i, item in enumerate(cases):
                    source = Report(account="Archived witness observations.", reporter_id=staff.id,
                                    incident_id=item.id, status="assigned")
                    session.add(source)
                    session.flush()
                    session.add(IncidentVillain(
                        incident_id=item.id, villain_id=villain_id if i < 3 else excluded_villain,
                        evidence_revision=1, status="confirmed" if i < 3 else "suggested", source="synthetic",
                        reason="Archive fixture", evidence_report_ids=[source.id], evidence_incident_ids=[],
                    ))
                session.commit()

            with api_client(engine) as client, patch("app.rag.linking.rank_links") as ranker:
                response = client.post("/auth/register", json={"username": "witness", "password": PASSWORD})
                self.assertEqual(response.status_code, 201)
                reporter = self.sign_in(client, "witness")
                investigator = self.sign_in(client, "investigator")
                analyst = self.sign_in(client, "analyst")
                self.assertEqual(client.get("/auth/me", headers=analyst).json()["role"], "analyst")
                raw = client.post("/reports", headers=reporter, json={
                    "account": "  Compass needles moved sideways.  ", "location": "Research Annex",
                    "observed_at": "2026-12-01T16:00:00Z",
                }).json()
                new = client.post(f"/investigator/reports/{raw['id']}/incident", headers=investigator,
                                  json={"summary": "An unexplained magnetic pulse."})
                self.assertEqual(new.status_code, 201, new.text)
                incident_id = new.json()["id"]
                base = f"/analyst/incidents/{incident_id}"
                self.assertEqual(client.get("/analyst/incidents", headers=reporter).status_code, 403)
                self.assertEqual(client.get(base, headers=investigator).status_code, 403)
                self.assertEqual(client.get(base, headers=analyst).json()["reports"][0]["account"], raw["account"])
                self.assertIn(incident_id, [item["id"] for item in client.get("/analyst/incidents", headers=analyst).json()])

                ranker.return_value = ranking(incident_id, villain_id, history)
                suggestion = client.post(base + "/link-suggestions", headers=analyst, json={"evidence_revision": 1})
                self.assertEqual(suggestion.status_code, 200, suggestion.text)
                data = suggestion.json()
                self.assertEqual([item["incident_id"] for item in data["related_incidents"]], history)
                self.assertEqual([item["villain"]["id"] for item in data["links"]], [villain_id])
                link = data["links"][0]
                self.assertCountEqual(link["evidence_incident_ids"], history[:3])
                self.assertEqual(len(link["evidence_report_ids"]), 4)
                self.assertEqual(link["status"], "suggested")
                repeated = client.post(base + "/link-suggestions", headers=analyst, json={"evidence_revision": 1})
                self.assertEqual(repeated.json()["links"][0]["id"], link["id"])

                features = {"evidence_revision": 1, "impact_level": 8, "energy_intensity": 7.5,
                            "source_reliability": 0.8, "ability_category": "electromagnetic",
                            "incident_type": "power_disruption", "related_incident_ids": history[:3],
                            "verified_report_ids": [raw["id"]]}
                invalid = client.post(base + "/assessments", headers=analyst,
                                      json={**features, "related_incident_ids": [incident_id]})
                self.assertEqual(invalid.status_code, 422)
                generated = client.post(base + "/assessments", headers=analyst, json=features)
                self.assertEqual(generated.status_code, 201, generated.text)
                assessment = generated.json()
                self.assertIn(assessment["suggested_level"], LEVELS)
                self.assertAlmostEqual(sum(assessment["probabilities"].values()), 1.0)
                self.assertEqual(assessment["features"]["incident_frequency_7d"], 3)
                self.assertIsNone(client.get(base, headers=analyst).json()["threat_level"])

                approved = client.post(base + f"/assessments/{assessment['id']}/review", headers=analyst,
                                       json={"decision": "confirmed", "reason": "Analyst reviewed sources.", "final_level": "High"})
                self.assertEqual(approved.status_code, 200, approved.text)
                self.assertEqual(client.get(base, headers=analyst).json()["threat_level"], "High")
                dismissed = client.post(base + "/assessments", headers=analyst, json=features).json()
                rejection = client.post(base + f"/assessments/{dismissed['id']}/review", headers=analyst,
                                        json={"decision": "rejected", "reason": "The estimate needs corroboration."})
                self.assertEqual(rejection.status_code, 200, rejection.text)
                self.assertEqual(rejection.json()["status"], "rejected")
                self.assertEqual(client.get(base, headers=analyst).json()["threat_level"], "High")
                pending = client.post(base + "/assessments", headers=analyst, json=features).json()
                extra = client.post("/reports", headers=reporter, json={"account": "Another source confirms the pulse."}).json()
                assigned = client.put(f"/investigator/reports/{extra['id']}/incident", headers=investigator,
                                      json={"incident_id": incident_id})
                self.assertEqual(assigned.status_code, 200, assigned.text)
                detail = client.get(base, headers=analyst).json()
                self.assertEqual(detail["status"], "needs_reassessment")
                self.assertEqual(detail["evidence_revision"], 2)
                self.assertEqual(detail["reviewed_revision"], 1)
                self.assertIn(incident_id, [item["id"] for item in client.get("/analyst/incidents", headers=analyst).json()])
                obsolete = client.post(base + f"/assessments/{pending['id']}/review", headers=analyst,
                                       json={"decision": "confirmed", "reason": "Old evidence.", "final_level": "Low"})
                self.assertEqual(obsolete.status_code, 409)
                stale_link = client.post(base + f"/links/{link['id']}/review", headers=analyst,
                                         json={"decision": "confirmed", "reason": "Old evidence."})
                self.assertEqual(stale_link.status_code, 409)
                current = client.post(base + "/link-suggestions", headers=analyst, json={"evidence_revision": 2})
                self.assertEqual(current.json()["links"][0]["id"], link["id"])
                verified = client.post(base + f"/links/{link['id']}/review", headers=analyst,
                                       json={"decision": "confirmed", "reason": "Verified the historical reports."})
                self.assertEqual(verified.status_code, 200, verified.text)
                self.assertEqual(verified.json()["status"], ReviewStatus.CONFIRMED.value)

    @unittest.skipUnless(os.getenv("FLAME_TEST_POSTGRES") == "1", "requires PostgreSQL")
    def test_upgrade_from_phase_two(self):
        with test_database() as engine:
            with tempfile.TemporaryDirectory() as directory:
                for name in ("001_reporter.sql", "002_investigator.sql"):
                    shutil.copy(MIGRATIONS / name, directory)
                with patch("scripts.init_db.MIGRATIONS", Path(directory)):
                    self.assertEqual(len(migrate(engine)), 2)
            with engine.begin() as connection:
                staff = connection.exec_driver_sql(
                    "INSERT INTO users (username, password_hash, role) VALUES ('legacy_i', 'fixture', 'investigator') RETURNING id"
                ).scalar_one()
                original = connection.exec_driver_sql(
                    "INSERT INTO incidents (summary, created_by) VALUES ('Existing case', %s) RETURNING id", (staff,)
                ).scalar_one()
                connection.exec_driver_sql(
                    "INSERT INTO reports (reporter_id, account, incident_id, status) VALUES (%s, 'Original text', %s, 'assigned')",
                    (staff, original),
                )
            self.assertEqual(migrate(engine), [path.name for path in sorted(MIGRATIONS.glob("*.sql"))][2:])
            self.assertEqual(migrate(engine), [])
            with Session(engine) as session:
                saved = session.get(Incident, original)
                self.assertEqual(saved.evidence_revision, 1)
                self.assertEqual(saved.evidence_updated_at, saved.created_at)
                self.assertEqual(session.scalar(select(Report).where(Report.incident_id == original)).account, "Original text")
