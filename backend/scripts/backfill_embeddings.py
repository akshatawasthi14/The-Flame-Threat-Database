"""Populate missing or outdated incident vectors with the configured Gemini model."""
import sys

from sqlalchemy import and_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import gemini_settings
from app.database import get_engine
from app.models.incident import Incident
from app.rag.embeddings import EmbeddingError, IncidentEmbedding, matching_embeddings, store_incident_embedding


def backfill(session: Session, model: str, api_key: str) -> int:
    query = select(Incident.id).outerjoin(IncidentEmbedding, and_(
        IncidentEmbedding.incident_id == Incident.id, *matching_embeddings(model),
    )).where(IncidentEmbedding.incident_id.is_(None)).order_by(Incident.id)
    missing_ids = list(session.scalars(query))
    session.rollback()
    written = 0
    for incident_id in missing_ids:
        if store_incident_embedding(session, incident_id, model, api_key):
            written += 1
    return written


def main() -> int:
    model, api_key = gemini_settings()
    if not api_key:
        print("Set GEMINI_API_KEY before running the embedding backfill.", file=sys.stderr)
        return 1
    try:
        with Session(get_engine()) as session:
            written = backfill(session, model, api_key)
    except EmbeddingError as exc:
        print(f"Backfill stopped. {exc} Run the same command to resume.", file=sys.stderr)
        return 1
    except (SQLAlchemyError, RuntimeError):
        print("Backfill could not access PostgreSQL. Check the connection, migrations, and database permissions.",
              file=sys.stderr)
        return 1
    print(f"Stored {written} incident embeddings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
