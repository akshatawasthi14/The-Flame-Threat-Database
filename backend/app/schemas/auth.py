from datetime import datetime

from pydantic import ConfigDict, Field

from app.schemas.common import RequestModel, ResponseModel


class LoginRequest(RequestModel):
    # spaces can be part of a password; the upper bound stops hashing of huge input
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(ResponseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(ResponseModel):
    id: int
    email: str
    role: str
    clearance: int
    is_active: bool
    created_at: datetime
