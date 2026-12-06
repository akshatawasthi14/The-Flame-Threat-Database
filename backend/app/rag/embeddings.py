import logging
from math import isfinite

from google import genai
from google.genai import errors, types
from httpx2 import TimeoutException, TransportError
from pgvector.sqlalchemy import VECTOR
from sqlalchemy import JSON, ForeignKey, Text, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.config import gemini_settings
from app.database import Base
from app.models.incident import Incident
from app.rag.text import cloud_text

DIMENSIONS = 768
TEXT_VERSION = 1
logger = logging.getLogger(__name__)


class IncidentEmbedding(Base):
    __tablename__ = "incident_embeddings"

    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True)
    model_name: Mapped[str] = mapped_column(Text)
    text_version: Mapped[int]
    embedding: Mapped[list[float]] = mapped_column(VECTOR(DIMENSIONS).with_variant(JSON(), "sqlite"))


class EmbeddingError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def embedding_text(summary: str, description: str | None, *, query: bool = False) -> str:
    title = cloud_text(summary, 1600) or "none"
    details = cloud_text(description, 2600) or ""
    if query:
        return f"task: search result | query: {title} {details}".strip()
    return f"title: {title} | text: {details or title}"


def generate_embedding(model: str, api_key: str, text: str) -> list[float]:
    if not api_key:
        raise EmbeddingError(503, "Incident embeddings need GEMINI_API_KEY.")

    options = types.HttpOptions(timeout=30000, retry_options=types.HttpRetryOptions(attempts=2))
    try:
        with genai.Client(api_key=api_key, vertexai=False, http_options=options) as client:
            response = client.models.embed_content(
                model=model, contents=text, config=types.EmbedContentConfig(output_dimensionality=DIMENSIONS),
            )
    except TimeoutException:
        raise EmbeddingError(504, "The embedding provider timed out.") from None
    except errors.APIError as exc:
        if exc.code == 429:
            raise EmbeddingError(429, "The embedding provider is busy. Try again shortly.") from None
        if exc.code in (401, 403):
            raise EmbeddingError(503, "The embedding provider rejected the configured credentials.") from None
        if exc.code in (408, 504):
            raise EmbeddingError(504, "The embedding provider timed out.") from None
        raise EmbeddingError(502, "The embedding provider could not process the request.") from None
    except TransportError:
        raise EmbeddingError(502, "The embedding provider is unavailable.") from None
    except ValueError:
        raise EmbeddingError(502, "The embedding provider returned an invalid result.") from None

    embeddings = response.embeddings or []
    values = embeddings[0].values if len(embeddings) == 1 else None
    if not values or len(values) != DIMENSIONS or not all(isfinite(value) for value in values) or not any(values):
        raise EmbeddingError(502, "The embedding provider returned an invalid vector.")
    return values


def matching_embeddings(model: str):
    return (IncidentEmbedding.model_name == model, IncidentEmbedding.text_version == TEXT_VERSION)


def store_incident_embedding(session: Session, incident_id: int, model: str, api_key: str) -> bool:
    """Index one committed incident and return whether a vector was written."""
    current_vector = session.scalar(select(IncidentEmbedding.incident_id).where(
        IncidentEmbedding.incident_id == incident_id, *matching_embeddings(model),
    ))
    if current_vector is not None:
        session.rollback()
        return False

    source = select(Incident.summary, Incident.description).where(Incident.id == incident_id)
    original = session.execute(source).one_or_none()
    session.rollback()
    if original is None:
        return False
    vector = generate_embedding(model, api_key, embedding_text(*original))

    # A text edit or deletion during Gemini's call makes this result stale.
    with session.begin():
        current = session.execute(source.with_for_update()).one_or_none()
        if current != original:
            return False
        record = insert(IncidentEmbedding).values(
            incident_id=incident_id, model_name=model, text_version=TEXT_VERSION, embedding=vector,
        )
        session.execute(record.on_conflict_do_update(index_elements=[IncidentEmbedding.incident_id], set_={
            "model_name": record.excluded.model_name,
            "text_version": record.excluded.text_version,
            "embedding": record.excluded.embedding,
        }))
    return True


def index_new_incident(session: Session, incident_id: int) -> None:
    if session.get_bind().dialect.name != "postgresql":
        return
    model, api_key = gemini_settings()
    try:
        store_incident_embedding(session, incident_id, model, api_key)
    except EmbeddingError as exc:
        logger.warning("Incident %s saved without an embedding. %s", incident_id, exc)
    except SQLAlchemyError:
        session.rollback()
        logger.warning("Incident %s saved, but its embedding could not be stored.", incident_id)
