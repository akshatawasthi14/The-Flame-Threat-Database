"""Shared request/response behaviour."""
from datetime import datetime, timedelta, timezone
from typing import Annotated, Generic, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

T = TypeVar("T")


class RequestModel(BaseModel):
    # unknown fields are errors: catches typos and attempts to set server-owned columns
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True,
                              use_enum_values=True, validate_default=True)


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(ResponseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


def _no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("NUL characters are not allowed")      # PostgreSQL text rejects them
    return value


def _past(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("timestamp must include a timezone")
    if value > datetime.now(timezone.utc) + timedelta(minutes=5):   # small clock drift allowed
        raise ValueError("timestamp cannot be in the future")
    return value


Text = Annotated[str, AfterValidator(_no_nul)]
EventTime = Annotated[datetime, AfterValidator(_past)]
Clearance = Annotated[int, Field(ge=1, le=4)]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
DbId = Annotated[int, Field(gt=0, le=2**31 - 1)]


def reject_nulls(model: BaseModel, fields: tuple[str, ...]) -> None:
    """PATCH: leaving a field out is fine, sending null for a required column is not."""
    for name in fields:
        if name in model.model_fields_set and getattr(model, name) is None:
            raise ValueError(f"{name} cannot be null")


def clean_list(values: list[str], lower: bool = False) -> list[str]:
    """Trim, drop blanks, remove case-insensitive duplicates, keep order."""
    out: dict[str, str] = {}
    for raw in values:
        item = " ".join(raw.split())
        if lower:
            item = item.lower()
        if len(item) > 80:
            raise ValueError("list entries are limited to 80 characters")
        if item:
            out.setdefault(item.lower(), item)
    return list(out.values())
