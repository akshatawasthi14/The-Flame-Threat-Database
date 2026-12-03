import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from google.genai import errors, types
from httpx2 import ConnectError, ReadTimeout
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.user import User
from app.rag.embeddings import DIMENSIONS, EmbeddingError, IncidentEmbedding, embedding_text, generate_embedding
from scripts.backfill_embeddings import backfill
from scripts.init_db import MIGRATIONS, migrate
from tests.test_reporter import test_database

MODEL = "gemini-embedding-2"
TEST_KEY = "embedding-test-only"
VECTOR = [1.0] + [0.0] * (DIMENSIONS - 1)


class GeminiEmbeddingTest(unittest.TestCase):
    def test_request_redacts_contact_and_uses_document_and_query_formats(self):
        title = "EMP test, call 212-555-0100"
        details = "Ice formed nearby. Email witness@example.test."
        for query in (False, True):
            with self.subTest(query=query), patch("app.rag.embeddings.genai.Client") as factory:
                request = factory.return_value.__enter__.return_value.models.embed_content
                request.return_value = types.EmbedContentResponse(embeddings=[types.ContentEmbedding(values=VECTOR)])
                text = embedding_text(title, details, query=query)
                self.assertEqual(generate_embedding(MODEL, TEST_KEY, text), VECTOR)
                args = request.call_args.kwargs
                self.assertEqual(args["model"], MODEL)
                self.assertEqual(args["config"].output_dimensionality, DIMENSIONS)
                self.assertIsNone(args["config"].task_type)
                self.assertTrue(args["contents"].startswith("task: search result" if query else "title:"))
                self.assertIn("[contact removed]", args["contents"])
                self.assertNotIn("212-555-0100", args["contents"])
                self.assertNotIn("witness@example.test", args["contents"])

    def test_missing_credentials_and_invalid_vectors(self):
        with patch("app.rag.embeddings.genai.Client") as client:
            with self.assertRaises(EmbeddingError) as raised:
                generate_embedding(MODEL, "", "Test summary")
            self.assertEqual(raised.exception.status_code, 503)
            client.assert_not_called()
            request = client.return_value.__enter__.return_value.models.embed_content
            for values in ([], [1.0], [0.0] * DIMENSIONS, [float("nan"), *VECTOR[1:]]):
                request.return_value = types.EmbedContentResponse(embeddings=[types.ContentEmbedding(values=values)])
                with self.assertRaises(EmbeddingError) as raised:
                    generate_embedding(MODEL, TEST_KEY, "Test summary")
                self.assertEqual(raised.exception.status_code, 502)

    def test_provider_error_messages_omit_details(self):
        failures = [(ReadTimeout(TEST_KEY), 504), (ConnectError(TEST_KEY), 502)]
        for code, expected in ((429, 429), (503, 502), (403, 503)):
            failures.append((errors.APIError(code, {"error": {"message": TEST_KEY}}), expected))
        with patch("app.rag.embeddings.genai.Client") as factory:
            request = factory.return_value.__enter__.return_value.models.embed_content
            for failure, status in failures:
                request.side_effect = failure
                with self.assertRaises(EmbeddingError) as raised:
                    generate_embedding(MODEL, TEST_KEY, "Test summary")
                self.assertEqual(raised.exception.status_code, status)
                self.assertNotIn(TEST_KEY, str(raised.exception))


@unittest.skipUnless(os.getenv("FLAME_TEST_POSTGRES") == "1", "requires PostgreSQL with pgvector")
class EmbeddingStorageTest(unittest.TestCase):
    def test_additive_migration_backfill_and_text_invalidation(self):
        with test_database() as engine, Session(engine) as session:
            with tempfile.TemporaryDirectory() as directory:
                for migration in sorted(MIGRATIONS.glob("*.sql"))[:5]:
                    shutil.copy(migration, directory)
                with patch("scripts.init_db.MIGRATIONS", Path(directory)):
                    self.assertEqual(len(migrate(engine)), 5)
            user = User(username="archivist", password_hash="unused", role="investigator")
            session.add(user)
            session.flush()
            case = Incident(summary="Floating vehicles", created_by=user.id)
            session.add(case)
            session.commit()
            case_id = case.id
            session.rollback()

            self.assertEqual(migrate(engine), ["006_incident_embeddings.sql"])
            self.assertEqual(session.get(Incident, case_id).summary, "Floating vehicles")
            with patch("app.rag.embeddings.generate_embedding", return_value=VECTOR) as generate:
                self.assertEqual(backfill(session, MODEL, TEST_KEY), 1)
                self.assertEqual(backfill(session, MODEL, TEST_KEY), 0)
                self.assertEqual(len(session.get(IncidentEmbedding, case_id).embedding), DIMENSIONS)

                session.get(Incident, case_id).status = "needs_reassessment"
                session.commit()
                self.assertEqual(backfill(session, MODEL, TEST_KEY), 0)
                self.assertEqual(generate.call_count, 1)

                session.get(Incident, case_id).description = "The cars briefly levitated."
                session.commit()
                self.assertIsNone(session.get(IncidentEmbedding, case_id))
                self.assertEqual(backfill(session, MODEL, TEST_KEY), 1)
                self.assertIn("cars briefly levitated", generate.call_args.args[2])
                self.assertEqual(backfill(session, "changed-model", TEST_KEY), 1)
                self.assertEqual(backfill(session, "changed-model", TEST_KEY), 0)
                self.assertEqual(session.get(IncidentEmbedding, case_id).model_name, "changed-model")
