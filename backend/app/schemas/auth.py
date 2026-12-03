from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.enums import Role

class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9_]{3,64}$")
    password: str = Field(min_length=12, max_length=128)

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: Role

class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
