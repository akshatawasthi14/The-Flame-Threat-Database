from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.enums import Role
from app.schemas.common import Clearance, RequestModel, ResponseModel, reject_nulls

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class UserCreate(RequestModel):
    model_config = {"extra": "forbid", "str_strip_whitespace": False}
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=10, max_length=128)
    role: Role = Role.ANALYST
    clearance: Clearance = 1

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.lower()


class UserUpdate(RequestModel):
    role: Role | None = None
    clearance: Clearance | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def check(self):
        reject_nulls(self, ("role", "clearance", "is_active"))
        return self


class AuditOut(ResponseModel):
    id: int
    user_id: int | None
    action: str
    entity_type: str
    entity_id: int | None
    timestamp: datetime
