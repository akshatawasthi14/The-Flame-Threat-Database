import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import database_url, token_settings
from app.auth.security import token_identity
from app.http import MAX_BODY_BYTES
from app.main import create_app
from app.models.session import AccessSession
from scripts.init_db import migrate
from tests.test_reporter import api_client, test_database

CREDENTIALS = {"username": "witness", "password": "Fictional test password"}


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        instant = cls(2026, 11, 30, 12, 1, 1, tzinfo=timezone.utc)
        return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)


class ReleaseSecurityTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"JWT_SECRET": "x" * 48, "APP_ENV": "development", "FRONTEND_ORIGINS": ""})
        env.start()
        self.addCleanup(env.stop)
        token_settings.cache_clear()
        self.addCleanup(token_settings.cache_clear)

    def test_signout_revokes_only_current_session_and_errors_hide_input(self):
        with test_database() as engine:
            if engine.dialect.name == "postgresql":
                migrate(engine)
            with api_client(engine) as client:
                ignored = client.post("/auth/register", json={**CREDENTIALS, "password": "wrong!"})
                self.assertEqual(ignored.status_code, 422)
                self.assertNotIn("wrong!", ignored.text)
                self.assertNotIn("input", ignored.text)
                self.assertEqual(client.post("/auth/register", json=CREDENTIALS).status_code, 201)
                tokens = [client.post("/auth/login", json=CREDENTIALS).json()["access_token"] for _ in range(2)]
                first, other = [{"Authorization": "Bearer " + value} for value in tokens]
                self.assertNotEqual(tokens[0], tokens[1])
                response = client.get("/auth/me", headers=first)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
                self.assertEqual(len(response.headers["X-Request-ID"]), 32)
                self.assertEqual(client.post("/auth/logout", headers=first).status_code, 204)
                self.assertEqual(client.get("/auth/me", headers=first).status_code, 401)
                self.assertEqual(client.post("/auth/logout", headers=first).status_code, 204)
                self.assertEqual(client.get("/auth/me", headers=other).status_code, 200)
                signing, signature = tokens[1].rsplit(".", 1)
                different = "A" if signature[0] != "A" else "B"
                invalid = {"Authorization": "Bearer " + signing + "." + different + signature[1:]}
                self.assertEqual(client.get("/auth/me", headers=invalid).status_code, 401)
                _, session_id = token_identity(tokens[1])
                with Session(engine) as session:
                    session.get(AccessSession, session_id).expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
                    session.commit()
                self.assertEqual(client.get("/auth/me", headers=other).status_code, 401)

    def test_login_limits_and_body_size(self):
        with test_database() as engine:
            if engine.dialect.name == "postgresql":
                migrate(engine)
            with api_client(engine) as client, patch("app.auth.rate_limit.datetime", FixedClock):
                attempted = {"username": "no_account", "password": "Incorrect test password"}
                for _ in range(12):
                    response = client.post("/auth/login", json=attempted, headers={"X-Forwarded-For": "192.0.2.1"})
                    self.assertEqual(response.status_code, 401)
                response = client.post("/auth/login", json={**attempted, "username": "NO_ACCOUNT"},
                                       headers={"X-Forwarded-For": "192.0.2.2"})
                self.assertEqual(response.status_code, 429)
                self.assertGreater(int(response.headers["Retry-After"]), 0)
                response = client.post("/auth/register", content=b"x" * (MAX_BODY_BYTES + 1))
                self.assertEqual(response.status_code, 413)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                streamed = client.post("/auth/register", content=iter([b"x" * MAX_BODY_BYTES, b"x"]))
                self.assertEqual(streamed.status_code, 413)
                self.assertEqual(client.get("/healthz").json(), {"status": "ok"})

    def test_production_headers_cors_and_database_url(self):
        with patch.dict(os.environ, {
            "APP_ENV": "production", "FRONTEND_ORIGINS": "https://flame.example",
            "DATABASE_URL": "postgresql://sample:example@db.example/flame?sslmode=require",
        }):
            database_url.cache_clear()
            self.addCleanup(database_url.cache_clear)
            self.assertEqual(database_url().drivername, "postgresql+psycopg")
            self.assertEqual(database_url().query["sslmode"], "require")
            with TestClient(create_app()) as client:
                self.assertEqual(client.get("/docs").status_code, 404)
                headers = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
                allowed = client.options("/auth/login", headers={**headers, "Origin": "https://flame.example"})
                self.assertEqual(allowed.status_code, 200)
                self.assertEqual(allowed.headers["Access-Control-Allow-Origin"], "https://flame.example")
                rejected = client.options("/auth/login", headers={**headers, "Origin": "https://other.example"})
                self.assertEqual(rejected.status_code, 400)
                self.assertNotIn("Access-Control-Allow-Origin", rejected.headers)
                self.assertIn("Strict-Transport-Security", client.get("/healthz").headers)

    @unittest.skipUnless(os.getenv("FLAME_TEST_POSTGRES") == "1", "requires PostgreSQL")
    def test_readiness_checks_applied_schema(self):
        with test_database() as engine, patch("app.routes.health.get_engine", return_value=engine):
            with api_client(engine) as client:
                self.assertEqual(client.get("/readyz").status_code, 503)
                self.assertIn("005_session_security.sql", migrate(engine))
                self.assertEqual(client.get("/readyz").json(), {"status": "ready"})
