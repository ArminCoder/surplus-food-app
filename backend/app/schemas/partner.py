import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import StoreCategory

# --- Partner ---


class PartnerCreate(BaseModel):
    name: str
    legal_name: str | None = None
    contact_name: str
    contact_phone: str
    contact_email: str
    fee_per_bag: int = 100
    free_until: date | None = None  # defaults to today + free period when omitted
    active: bool = True


class PartnerUpdate(BaseModel):
    name: str | None = None
    legal_name: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    fee_per_bag: int | None = None
    free_until: date | None = None
    active: bool | None = None


class PartnerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    legal_name: str | None
    contact_name: str
    contact_phone: str
    contact_email: str
    fee_per_bag: int
    free_until: date
    active: bool
    created_at: datetime


# --- Store ---


class StoreCreate(BaseModel):
    partner_id: uuid.UUID
    name: str
    address: str
    municipality: str
    lat: float
    lng: float
    category: StoreCategory
    photo_url: str | None = None
    description: str | None = None
    active: bool = True


class StoreUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    municipality: str | None = None
    lat: float | None = None
    lng: float | None = None
    category: StoreCategory | None = None
    photo_url: str | None = None
    description: str | None = None
    active: bool | None = None


class StoreRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    partner_id: uuid.UUID
    name: str
    address: str
    municipality: str
    lat: float
    lng: float
    category: str
    photo_url: str | None
    description: str | None
    active: bool


# --- Partner staff ---


class StaffCreate(BaseModel):
    partner_id: uuid.UUID
    email: str
    password: str
    name: str
    active: bool = True


class StaffUpdate(BaseModel):
    name: str | None = None
    active: bool | None = None
    password: str | None = None


class StaffRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    partner_id: uuid.UUID
    email: str
    name: str
    active: bool
