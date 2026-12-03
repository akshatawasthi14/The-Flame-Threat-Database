import os
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.config import token_settings
from app.models.incident import Incident
from app.models.link import IncidentVillain
from app.models.user import User
from app.models.villain import Villain
from scripts.init_db import MIGRATIONS, migrate
from tests.test_reporter import api_client, test_database

PASSWORD = "Fictional staff password"


def at(day):
    return datetime(2026, 11, day, 15, tzinfo=timezone.utc)


class LeaderWorkflowTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"JWT_SECRET": "x" * 48, "GEMINI_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)
        token_settings.cache_clear()
        self.addCleanup(token_settings.cache_clear)

    def sign_in(self, client, username):
        response = client.post("/auth/login", json={"username": username, "password": PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    def test_dashboard_leads_map_and_reassessment(self):
        with test_database() as engine:
            if engine.dialect.name == "postgresql":
                self.assertEqual(migrate(engine), [file.name for file in sorted(MIGRATIONS.glob("*.sql"))])
                self.assertEqual(migrate(engine), [])
            with Session(engine) as session:
                staff = User(username="archive", role="investigator", password_hash=hash_password(PASSWORD))
                admin = User(username="admin", role="admin", password_hash=hash_password(PASSWORD))
                villain = Villain(name="Flux Warden", aliases=[], abilities=["Pulse"], affiliations=[],
                                  characteristics="Archive dossier.", status="active")
                session.add_all([staff, admin, villain])
                session.flush()
                records = [
                    Incident(summary="Midtown outage", location="Manhattan", observed_at=at(29),
                             borough="Manhattan", latitude=40.751, longitude=-73.979,
                             created_by=staff.id, status="reviewed", reviewed_revision=1,
                             threat_level="Critical", linking_status="linked", link_reviewed_revision=1),
                    Incident(summary="Brooklyn anomaly", location="Downtown Brooklyn", observed_at=at(26),
                             created_by=staff.id, status="reviewed", reviewed_revision=1,
                             threat_level="Low", linking_status="linked", link_reviewed_revision=1),
                    Incident(summary="Queens observations", location="Queens", observed_at=at(27),
                             created_by=staff.id, status="reviewed", reviewed_revision=1,
                             threat_level="Medium", linking_status="unlinked", link_reviewed_revision=1),
                    Incident(summary="Unknown location", created_by=staff.id),
                    Incident(summary="A second Midtown account", location="Manhattan", observed_at=at(28),
                             borough="Manhattan", latitude=40.752, longitude=-73.978,
                             created_by=staff.id, status="reviewed", reviewed_revision=1,
                             threat_level="Low", linking_status="unknown", link_reviewed_revision=1),
                ]
                session.add_all(records)
                session.flush()
                high_id, low_id, medium_id, unmapped_id, unknown_id = [row.id for row in records]
                villain_id = villain.id
                for row, state in [(records[0], "confirmed"), (records[1], "confirmed"), (records[2], "suggested")]:
                    session.add(IncidentVillain(incident_id=row.id, villain_id=villain.id, evidence_revision=1,
                                 reason="Archive evidence", status=state, source="synthetic",
                                 evidence_incident_ids=[], evidence_report_ids=[]))
                session.commit()

            with api_client(engine) as client:
                admin = self.sign_in(client, "admin")
                for username in ("leader", "analyst", "investigator"):
                    created = client.post("/admin/users", headers=admin, json={
                        "username": username, "password": PASSWORD, "role": username,
                    })
                    self.assertEqual(created.status_code, 201, created.text)
                leader = self.sign_in(client, "leader")
                analyst = self.sign_in(client, "analyst")
                investigator = self.sign_in(client, "investigator")
                self.assertEqual(client.post("/auth/register", json={
                    "username": "witness", "password": PASSWORD,
                }).status_code, 201)
                reporter = self.sign_in(client, "witness")
                self.assertEqual(client.get("/leader/incidents", headers=reporter).status_code, 403)
                self.assertEqual(client.get("/admin/users", headers=leader).status_code, 403)
                self.assertEqual(client.get("/admin/users", headers=admin).status_code, 200)
                unrestricted = client.get("/leader/incidents", headers=leader)
                self.assertEqual(unrestricted.status_code, 200, unrestricted.text)
                self.assertEqual([row["id"] for row in unrestricted.json()["incidents"]],
                                 [high_id, unknown_id, medium_id, low_id, unmapped_id])
                oldest = client.get("/leader/incidents?order=oldest&limit=2", headers=leader).json()
                self.assertEqual([row["id"] for row in oldest["incidents"]], [low_id, medium_id])
                self.assertEqual(oldest["total"], 5)
                filtered = client.get("/leader/incidents?borough=Brooklyn&q=Downtown&threat_level=Low", headers=leader)
                self.assertEqual([row["id"] for row in filtered.json()["incidents"]], [low_id])
                date_filter = client.get("/leader/incidents", headers=leader, params={
                    "observed_from": "2026-11-26T00:00:00Z", "observed_until": "2026-11-28T00:00:00Z",
                })
                self.assertEqual([row["id"] for row in date_filter.json()["incidents"]], [medium_id, low_id])

                leads = client.get("/leader/villains?q=Flux", headers=leader)
                self.assertEqual(leads.status_code, 200, leads.text)
                self.assertEqual(leads.json()["leads"][0]["incident_count"], 2)
                self.assertEqual(client.get(f"/leader/villains/{villain_id}", headers=leader).json()["villain"]["abilities"], ["Pulse"])
                selected = client.get(f"/leader/incidents?villain_id={villain_id}", headers=leader).json()
                self.assertEqual([row["id"] for row in selected["incidents"]], [high_id, low_id])
                self.assertTrue(selected["incidents"][0]["villains"][0]["current"])
                self.assertEqual(len(client.get(f"/leader/incidents/{medium_id}", headers=leader).json()["confirmed_links"]), 0)
                mapped = client.get("/leader/heatmap", headers=leader)
                self.assertEqual(mapped.status_code, 200, mapped.text)
                self.assertEqual(mapped.json()["unmapped_count"], 1)
                self.assertEqual({row["band"] for row in mapped.json()["zones"]}, {"low", "moderate", "high"})
                self.assertEqual(next(row for row in mapped.json()["zones"] if row["band"] == "high")["count"], 2)
                self.assertEqual(next(row for row in mapped.json()["points"] if row["incident_id"] == high_id)["precision"], "recorded")
                self.assertEqual(next(row for row in mapped.json()["points"] if row["incident_id"] == low_id)["precision"], "approximate")
                self.assertEqual(len(client.get("/leader/heatmap?borough=Brooklyn", headers=leader).json()["points"]), 1)

                submitted = client.post("/reports", headers=reporter, json={"account": "  A blue flash at the plaza.  "}).json()
                created = client.post(f"/investigator/reports/{submitted['id']}/incident", headers=investigator,
                                      json={"summary": "Plaza flash.", "borough": "Queens", "latitude": 40.73})
                self.assertEqual(created.status_code, 422)
                created = client.post(f"/investigator/reports/{submitted['id']}/incident", headers=investigator,
                                      json={"summary": "Plaza flash.", "borough": "Queens"})
                self.assertEqual(created.status_code, 201, created.text)
                incident_id = created.json()["id"]
                route = f"/analyst/incidents/{incident_id}"
                investigation = client.post(route + "/assessments", headers=analyst, json={
                    "evidence_revision": 1, "impact_level": 3, "energy_intensity": 2, "source_reliability": 0.7,
                    "ability_category": "unknown", "incident_type": "other",
                }).json()
                review = client.post(route + f"/assessments/{investigation['id']}/review", headers=analyst, json={
                    "decision": "confirmed", "reason": "Brief disturbance.", "final_level": "Medium",
                })
                self.assertEqual(review.status_code, 200, review.text)
                state = client.get(f"/leader/incidents/{incident_id}", headers=leader).json()
                self.assertTrue(state["review"]["classification_current"])
                self.assertFalse(state["review"]["analyst_reviewed"])
                status = client.put(route + "/linking-status", headers=analyst, json={
                    "evidence_revision": 1, "status": "unknown", "reason": "No credible identification.",
                })
                self.assertEqual(status.status_code, 200, status.text)
                state = client.get(f"/leader/incidents/{incident_id}", headers=leader).json()
                self.assertTrue(state["review"]["analyst_reviewed"])
                self.assertEqual(state["review"]["linking_status"], "unknown")
                self.assertEqual(state["reports"][0]["account"], submitted["account"])
                self.assertEqual(state["assessments"][0]["final_level"], "Medium")

                fresh = client.post("/reports", headers=reporter, json={"account": "A second witness."}).json()
                self.assertEqual(client.put(f"/investigator/reports/{fresh['id']}/incident", headers=investigator,
                                            json={"incident_id": incident_id}).status_code, 200)
                state = client.get(f"/leader/incidents/{incident_id}", headers=leader).json()["review"]
                self.assertTrue(state["needs_reassessment"])
                self.assertFalse(state["classification_current"])
                self.assertEqual(state["last_linking_status"], "unknown")
                self.assertEqual(state["threat_level"], "Medium")
                request = client.post(f"/leader/incidents/{high_id}/reassessment", headers=leader,
                                      json={"reason": "Review timing against the new reports."})
                self.assertEqual(request.status_code, 200, request.text)
                self.assertEqual(request.json()["reassessment_reason"], "Review timing against the new reports.")
                self.assertFalse(request.json()["review"]["villains"][0]["current"])
                self.assertIn(high_id, [row["id"] for row in client.get("/analyst/incidents", headers=analyst).json()])
                leads = client.get("/leader/villains?q=Flux", headers=leader).json()
                self.assertEqual(leads["leads"][0]["current_incident_count"], 1)

    @unittest.skipUnless(os.getenv("FLAME_TEST_POSTGRES") == "1", "requires PostgreSQL")
    def test_upgrade_preserves_confirmed_link_and_review_history(self):
        with test_database() as engine:
            with tempfile.TemporaryDirectory() as directory:
                for path in sorted(MIGRATIONS.glob("*.sql"))[:3]:
                    shutil.copy(path, directory)
                with patch("scripts.init_db.MIGRATIONS", Path(directory)):
                    self.assertEqual(len(migrate(engine)), 3)
            with engine.begin() as conn:
                author = conn.exec_driver_sql(
                    "INSERT INTO users(username,password_hash,role) VALUES ('legacy','fixture','analyst') RETURNING id"
                ).scalar_one()
                source = conn.exec_driver_sql(
                    "INSERT INTO villains(name,aliases,abilities,affiliations,characteristics,status) "
                    "VALUES ('Legacy villain','[]','[]','[]','Original profile','active') RETURNING id"
                ).scalar_one()
                case = conn.exec_driver_sql(
                    "INSERT INTO incidents(summary,created_by,status,threat_level,reviewed_revision) "
                    "VALUES ('Existing reviewed incident',%s,'reviewed','High',1) RETURNING id", (author,)
                ).scalar_one()
                conn.exec_driver_sql(
                    "INSERT INTO incident_villains(incident_id,villain_id,evidence_revision,status,source,reason,"
                    "evidence_incident_ids,evidence_report_ids) VALUES (%s,%s,1,'confirmed','manual','Original evidence','[]','[]')",
                    (case, source),
                )
            self.assertEqual(migrate(engine), [path.name for path in sorted(MIGRATIONS.glob("*.sql"))][3:])
            self.assertEqual(migrate(engine), [])
            with Session(engine) as session:
                record = session.get(Incident, case)
                self.assertTrue(record.analyst_reviewed)
                self.assertEqual(record.threat_level, "High")
                self.assertEqual(record.current_linking_status, "linked")
