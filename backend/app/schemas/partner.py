import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


# --- Partner panel: auth (M4) ---


class StaffLoginRequest(BaseModel):
    email: str
    password: str


class StaffMeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    partner_id: uuid.UUID
    email: str
    name: str


# --- Partner panel: weekly plan (M4) ---


class WeeklyPlanRow(BaseModel):
    weekday: int = Field(ge=0, le=6)  # 0 = Monday .. 6 = Sunday
    quantity: int
    price: int  # feninga
    original_value: int  # feninga
    pickup_start: time  # local time
    pickup_end: time  # local time
    bag_description: str
    active: bool = True


class WeeklyPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: int
    quantity: int
    price: int
    original_value: int
    pickup_start: time
    pickup_end: time
    bag_description: str
    active: bool


class WeeklyPlanPut(BaseModel):
    rows: list[WeeklyPlanRow]

    @model_validator(mode="after")
    def _unique_weekdays(self) -> "WeeklyPlanPut":
        weekdays = [row.weekday for row in self.rows]
        if len(weekdays) != len(set(weekdays)):
            raise ValueError("Svaki dan smije imati najviše jedan red.")
        return self


# --- Partner panel: today's offer (M4) ---


class OfferRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID
    date: date
    quantity_total: int
    quantity_reserved: int
    price: int
    original_value: int
    pickup_start: datetime
    pickup_end: datetime
    bag_description: str
    status: str


class ReservationRead(BaseModel):
    """Today-list view: customer name, code, status and pickup/fee details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str | None = None
    quantity: int
    pickup_code: str
    status: str
    picked_up_at: datetime | None = None
    fee_snapshot: int | None = None
    created_at: datetime


class PickupByCodeRequest(BaseModel):
    store_id: uuid.UUID
    code: str


class TodayRead(BaseModel):
    offer: OfferRead | None
    reservations: list[ReservationRead]


class OfferQuantityUpdate(BaseModel):
    quantity: int


# --- Partner numbers (M7) ---


class PartnerStatsRead(BaseModel):
    bags_offered: int
    bags_sold: int
    bags_picked_up: int
    bags_no_show: int
    money_earned: int  # feninga, Σ price_snapshot × quantity over picked_up
    fee: int  # feninga, Σ fee_snapshot over picked_up
