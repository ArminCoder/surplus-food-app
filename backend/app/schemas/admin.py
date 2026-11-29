import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AdminLoginRequest(BaseModel):
    email: str
    password: str


class AdminRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str


class UserAdminRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone: str | None
    name: str | None
    blocked_until: datetime | None
    block_reason: str | None
    block_source: str | None
    created_at: datetime


class BlockRequest(BaseModel):
    reason: str | None = None
