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


# --- Numbers and statements (M7) ---


class AdminDashboardRead(BaseModel):
    active_offers: int
    bags_offered: int
    bags_reserved: int
    bags_picked_up: int
    bags_no_show: int
    no_show_rate: float


class StatementRow(BaseModel):
    partner_id: uuid.UUID
    partner_name: str
    bags_picked_up: int
    fee_total: int  # feninga
