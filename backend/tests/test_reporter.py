import os
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from app.config import database_url, token_settings
from app.database import Base, get_session
from app.main import create_app
from scripts.init_db import migrate


@contextmanager
def test_database(*, single_connection=False):
    if os.getenv("FLAME_TEST_POSTGRES") != "1":
        if single_connection:
            # A browser can issue concurrent requests. Give each thread its own SQLite connection.
            with TemporaryDirectory() as directory:
                db_path = Path(directory) / "browser.db"
                engine = create_engine("sqlite:///" + db_path.as_posix())
                try:
                    Base.metadata.create_all(engine)
                    yield engine
                finally:
                    engine.dispose()
            return
        engine = create_engine("sqlite://", poolclass=StaticPool,
                               connect_args={"check_same_thread": False})
        try:
            Base.metadata.create_all(engine)
            yield engine
        finally:
            engine.dispose()
        return

    url = database_url()
    schema = "reporter_test_" + uuid4().hex
    admin = create_engine(url)
    engine = create_engine(url, **({"pool_size": 1, "max_overflow": 0} if single_connection else {}))

    @event.listens_for(engine, "connect")
    def use_test_schema(connection, _record):
        connection.autocommit = True
        try:
            connection.execute(f'SET search_path TO "{schema}", public')
        finally:
            connection.autocommit = False

    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))
        admin.dispose()
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True, if_exists=True))
        admin.dispose()


def api_client(engine):
    app = create_app()

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    return TestClient(app)


class ReporterWorkflowTest(unittest.TestCase):
    def register(self, client, username):
        credentials = {"username": username, "password": "Fictional test password"}
        response = client.post("/auth/register", json=credentials)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["role"], "reporter")
        self.assertNotIn("password_hash", response.json())
        return credentials

    def sign_in(self, client, credentials):
        response = client.post("/auth/login", json=credentials)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["token_type"], "bearer")
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    def test_reporter_flow(self):
        with patch.dict(os.environ, {"JWT_SECRET": "x" * 48, "JWT_TTL_MINUTES": "60"}):
            token_settings.cache_clear()
            self.addCleanup(token_settings.cache_clear)
            with test_database() as engine:
                if engine.dialect.name == "postgresql":
                    self.assertIn("001_reporter.sql", migrate(engine))
                    self.assertEqual(migrate(engine), [])

                with api_client(engine) as client:
                    alice = self.register(client, "Alice")
                    duplicate = client.post("/auth/register", json={**alice, "username": "alice"})
                    self.assertEqual(duplicate.status_code, 409)
                    self.assertEqual(client.post("/auth/register",
                                                 json={**alice, "role": "admin"}).status_code, 422)
                    invalid_login = client.post("/auth/login", json={**alice, "password": "wrong password"})
                    self.assertEqual(invalid_login.status_code, 401)
                    headers = self.sign_in(client, alice)
                    body = {"account": "  The screens flickered.\nThe lights went out.  "}
                    self.assertEqual(client.post("/reports", json=body).status_code, 401)
                    self.assertEqual(client.post("/reports", headers=headers,
                                                 json={"account": "  "}).status_code, 422)
                    self.assertEqual(client.post("/reports", headers=headers,
                                                 json={**body, "reporter_id": 2}).status_code, 422)
                    response = client.post("/reports", headers=headers, json=body)
                    self.assertEqual(response.status_code, 201, response.text)
                    report = response.json()
                    self.assertEqual(report["account"], body["account"])
                    self.assertIsNone(report["observed_at"])
                    self.assertEqual(report["status"], "submitted")
                    self.assertEqual(client.get("/reports/me", headers=headers).json(), [report])

                with api_client(engine) as client:
                    path = f"/reports/{report['id']}"
                    self.assertEqual(client.get(path, headers=headers).json(), report)
                    bob = self.sign_in(client, self.register(client, "Bob"))
                    self.assertEqual(client.get("/reports/me", headers=bob).json(), [])
                    self.assertEqual(client.get(path, headers=bob).status_code, 404)
